import json
import math
import random
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.hash_table import HashTable
from src.graph import (
    load_geojson_graph,
    apply_existing_roads_directions,
    _find_segment_geometry,
)
from src.optimization.delivery_optimizer import (
    make_distance_fn,
    load_landmarks_by_name,
    required_format,
    sort_orders_by_priority,
    group_by_priority,
    plan_delivery_order,
)
from src.optimization.weighted_graph import build_stops_graph
from src.optimization.mst import LazyPrimMST, mst_visit_order
from src.optimization.lp_checker import calc_stops_time, lp_check_group
from src.navigation.Dijkstra import route_delivery_stops
landmarks_path = str(PROJECT_ROOT / "data" / "processed" / "landmarks.json")
orders_path = str(PROJECT_ROOT / "data" / "processed" / "orders.json")
min_batch_size = 1
max_batch_size = 16
trials = 15
speed = 10.0
class RoadEdge:
    def __init__(self, u, v, weight):
        self.u = u
        self.v = v
        self.weight = weight
    def from_vertex(self):
        return self.u
    def to_vertex(self):
        return self.v
class RoadGraph:
    def __init__(self, graph_dict):
        self.adj = {}
        for u, neighbors in graph_dict.items():
            self.adj[u] = []
            for v, distance, name, geometry, sid in neighbors:
                self.adj[u].append(RoadEdge(u, v, distance))
    def get_neighbors(self, node_id):
        return self.adj.get(node_id, [])
def get_home_info(stop):
    target = stop.get("target")
    if target and target.get("lat") is not None and target.get("lon") is not None:
        return target["lat"], target["lon"], target.get("name", "Customer Home")
    if stop.get("lat") is not None and stop.get("lon") is not None:
        return stop["lat"], stop["lon"], stop.get("name", "Customer Home")
    return None
def add_segment(p1, p2, step_size, lats_list, lons_list):
    lat1, lon1 = p1
    lat2, lon2 = p2
    dist = math.hypot(lon2 - lon1, lat2 - lat1)
    steps = max(1, int(dist / step_size))
    for s in range(steps):
        t = s / steps
        lats_list.append(lat1 + t * (lat2 - lat1))
        lons_list.append(lon1 + t * (lon2 - lon1))
print("=" * 65)
print(f"MST Efficiency & Dynamic Batch Tests ({trials} trials | size {min_batch_size}..{max_batch_size})")
print("=" * 65)
with open(orders_path, "r", encoding="utf-8") as f:
    raw_orders = json.load(f)
all_orders = raw_orders if isinstance(raw_orders, list) else raw_orders.get("orders", [])
pending = [o for o in all_orders if o.get("status", "pending") == "pending"]
landmarks = load_landmarks_by_name(landmarks_path)
nodes, geo_graph = load_geojson_graph()
raw_graph = apply_existing_roads_directions(geo_graph)
road_graph = RoadGraph(raw_graph)
get_dist = make_distance_fn(road_graph)
lp_checked_groups = 0
mst_optimal = 0
lp_improved = 0
mst_fallback = 0
total_saved_sec = 0.0
total_gap_pct = 0.0
last_plan = None
last_route = None
for t in range(1, trials + 1):
    batch_size = random.randint(min_batch_size, min(max_batch_size, len(pending)))
    batch = random.sample(pending, batch_size)
    ids_str = [o["order_id"] for o in batch]
    prios_str = [o["priority"] for o in batch]
    print(f"\n--- Trial {t}/{trials} (size={batch_size}) | Orders={ids_str} | Priorities={prios_str} ---")
    start_name = "Gad Restaurant - Fifth Settlement"
    start_stop = required_format({"name": start_name}, landmarks)
    formatted = [required_format(o, landmarks) for o in batch]
    sorted_orders = sort_orders_by_priority(formatted)
    groups = group_by_priority(sorted_orders)
    curr = start_stop
    for g_idx, group in enumerate(groups, 1):
        if len(group) == 1:
            curr = group[0]
            continue
        stops = [curr] + group
        sg = build_stops_graph(stops, get_dist)
        mst = LazyPrimMST(sg)
        order_idx = mst_visit_order(mst.edges(), sg.V(), start=0)
        mst_stops = [stops[i] for i in order_idx if i != 0]
        mst_time = calc_stops_time([curr] + mst_stops, get_dist, speed)
        if len(group) > 5:
            mst_fallback += 1
            print(
                f"  Group {g_idx} (priority={group[0]['priority']}, size={len(group)}): "
                f"MST={mst_time:.1f}s -> MST APPROXIMATION (size > 5)"
            )
            curr = mst_stops[-1]
            continue
        lp_order, lp_time = lp_check_group(curr, group, get_dist, speed, mst_time)
        lp_checked_groups += 1
        if lp_order is not None and lp_time < mst_time - 1e-6:
            lp_improved += 1
            saved_sec = mst_time - lp_time
            gap_pct = (saved_sec / lp_time) * 100.0 if lp_time > 0 else 0.0
            total_saved_sec += saved_sec
            total_gap_pct += gap_pct
            print(
                f"  Group {g_idx} (priority={group[0]['priority']}, size={len(group)}): "
                f"MST={mst_time:.1f}s vs LP={lp_time:.1f}s -> LP saved {saved_sec:.1f}s ({gap_pct:.1f}% gap)"
            )
            curr = lp_order[-1]
        else:
            mst_optimal += 1
            print(
                f"  Group {g_idx} (priority={group[0]['priority']}, size={len(group)}): "
                f"MST={mst_time:.1f}s -> MST ALREADY OPTIMAL!"
            )
            curr = mst_stops[-1]
    plan = plan_delivery_order(batch, get_dist, landmarks_path=landmarks_path, speed_mps=speed)
    route = route_delivery_stops(road_graph, plan["start_stop"], plan["route_stops"])
    last_plan = plan
    last_route = route
    assert len(plan["route_stops"]) == len(batch) + 1, "Missing stops!"
    assert route["reachable"], f"Unreachable leg in Trial {t}!"
    assert abs(plan["total_distance"] - route["total_cost"]) < 1e-5, (
        f"Distance mismatch in Trial {t}: {plan['total_distance']} vs {route['total_cost']}"
    )
    print(
        f"  [PASS] Full Pipeline: dist={plan['total_distance']:.1f}m | "
        f"trip={plan['total_time'] / 60:.2f}min"
    )
opt_rate = (mst_optimal / lp_checked_groups * 100.0) if lp_checked_groups > 0 else 0.0
avg_gap = (total_gap_pct / lp_improved) if lp_improved > 0 else 0.0
print("\n" + "=" * 65)
print("MST EFFICIENCY SUMMARY")
print("=" * 65)
print(f"LP-verified groups (size <= 5)  : {lp_checked_groups}")
print(f"MST was already OPTIMAL         : {mst_optimal} / {lp_checked_groups} ({opt_rate:.1f}%)")
print(f"LP improved on MST              : {lp_improved} / {lp_checked_groups}")
if lp_improved > 0:
    print(f"Avg MST gap when LP improved    : {avg_gap:.2f}%")
    print(f"Total time saved by LP          : {total_saved_sec:.1f}s ({total_saved_sec / 60:.2f} min)")
print(f"Large groups (size > 5, MST)    : {mst_fallback}")
print("=" * 65)

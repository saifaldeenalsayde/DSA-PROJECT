import json
import random
import sys
import time
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.graph import load_geojson_graph, apply_existing_roads_directions, plot_dijkstra_route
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
batch_size = 5
trials = 10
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
print("=" * 65)
print(f"random batch tests ({trials} trials x {batch_size} random orders)")
print("=" * 65)
with open(orders_path, "r", encoding="utf-8") as f:
    all_orders = json.load(f)
pending = [o for o in all_orders if o.get("status", "pending") == "pending"]
landmarks = load_landmarks_by_name(landmarks_path)
nodes, geo_graph = load_geojson_graph()
raw_graph = apply_existing_roads_directions(geo_graph)
road_graph = RoadGraph(raw_graph)
get_dist = make_distance_fn(road_graph)
total_groups = 0
mst_ok = 0
lp_better = 0
total_saved_pct = 0.0
last_plan = None
last_route = None
for t in range(1, trials + 1):
    batch = random.sample(pending, min(batch_size, len(pending)))
    ids_str = [o["order_id"] for o in batch]
    prios_str = [o["priority"] for o in batch]
    print(f"\n--- Trial {t}/{trials} | Orders={ids_str} | Raw Priorities={prios_str} ---")
    start_name = batch[0]["start_stop"]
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
        lp_order, lp_time = lp_check_group(curr, group, get_dist, speed, mst_time)
        total_groups += 1
        if lp_order is not None and lp_time < mst_time - 1e-6:
            lp_better += 1
            saved_sec = mst_time - lp_time
            saved_pct = (saved_sec / mst_time) * 100.0 if mst_time > 0 else 0.0
            total_saved_pct += saved_pct
            print(
                f"  Group {g_idx} (priority={group[0]['priority']}, size={len(group)}): "
                f"MST={mst_time:.1f}s vs LP={lp_time:.1f}s -> LP saved {saved_sec:.1f}s ({saved_pct:.1f}%)"
            )
            curr = lp_order[-1]
        else:
            mst_ok += 1
            print(
                f"  Group {g_idx} (priority={group[0]['priority']}, size={len(group)}): "
                f"MST={mst_time:.1f}s -> MST ALREADY OPTIMAL!"
            )
            curr = mst_stops[-1]
    t0 = time.time()
    plan = plan_delivery_order(batch, get_dist, landmarks_path=landmarks_path, speed_mps=speed)
    route = route_delivery_stops(road_graph, plan["start_stop"], plan["route_stops"])
    ms = (time.time() - t0) * 1000.0
    last_plan = plan
    last_route = route
    assert len(plan["route_stops"]) == len(batch), "Missing stops!"
    assert route["reachable"], f"Unreachable leg in Trial {t}!"
    assert abs(plan["total_distance"] - route["total_cost"]) < 1e-5, (
        f"Distance mismatch in Trial {t}: {plan['total_distance']} vs {route['total_cost']}"
    )
    print(
        f"  [PASS] Full Pipeline: dist={plan['total_distance']:.1f}m | "
        f"time={plan['total_time'] / 60:.2f}min | {ms:.1f}ms"
    )
print("=" * 65)
print("MST vs LP SUMMARY")
print("=" * 65)
print(f"Total multi-order groups tested : {total_groups}")
print(f"MST was already optimal         : {mst_ok} / {total_groups}")
print(f"LP improved on MST              : {lp_better} / {total_groups}")
if lp_better > 0:
    avg_save = total_saved_pct / lp_better
    print(f"Average time saved when LP won  : {avg_save:.1f}%")
print("=" * 65)
plot_dijkstra_route(nodes, raw_graph, last_route, last_plan["route_stops"])
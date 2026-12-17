import json
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.navigation.directed_graph import DirectedGraph
from src.navigation.Dijkstra import route_delivery_stops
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

locations_path = str(PROJECT_ROOT / "data" / "processed" / "locations.json")
roads_path = str(PROJECT_ROOT / "data" / "processed" / "existing_roads.json")
landmarks_path = str(PROJECT_ROOT / "data" / "processed" / "landmarks.json")
orders_path = str(PROJECT_ROOT / "data" / "processed" / "orders.json")

min_batch_size = 1
max_batch_size = 16
trials = 15
speed = 10.0
print("=" * 65)
print(f"MST Efficiency & Dynamic Batch Tests ({trials} trials | size {min_batch_size}..{max_batch_size})")
print("=" * 65)
with open(orders_path, "r", encoding="utf-8") as f:
    all_orders = json.load(f)
pending = []
for o in all_orders:
    if o.get("status", "pending") == "pending":
        pending.append(o)
landmarks = load_landmarks_by_name(landmarks_path)
road_graph = DirectedGraph()
road_graph.load_from_files(locations_path, roads_path, landmarks_path)
get_dist = make_distance_fn(road_graph)
start_stop = required_format({"name": "Gad Restaurant - Fifth Settlement"}, landmarks)
lp_checked_groups = 0
mst_optimal = 0
lp_improved = 0
mst_fallback = 0
total_saved_sec = 0.0
total_gap_pct = 0.0
for i in range(1, trials + 1):
    batch_size = random.randint(min_batch_size, min(max_batch_size, len(pending)))
    batch = random.sample(pending, batch_size)
    ids = [o["order_id"] for o in batch]
    prios = [o["priority"] for o in batch]
    print(f"\n--- Trial {i}/{trials} (size={batch_size}) | Orders={ids} | Priorities={prios} ---")
    formatted = [required_format(o, landmarks) for o in batch]
    sorted_orders = sort_orders_by_priority(formatted)
    groups = group_by_priority(sorted_orders)
    curr = start_stop
    g_idx = 0
    for group in groups:
        g_idx += 1
        if len(group) == 1:
            curr = group[0]
            continue
        stops = [curr] + group
        sg = build_stops_graph(stops, get_dist)
        mst = LazyPrimMST(sg)
        order_idx = mst_visit_order(mst.edges(), sg.V(), start=0)
        mst_stops = []
        for idx in order_idx:
            if idx != 0:
                mst_stops.append(stops[idx])
        mst_time = calc_stops_time([curr] + mst_stops, get_dist, speed)
        prio = group[0]["priority"]
        if len(group) > 5:
            mst_fallback += 1
            print(
                f"  Group {g_idx} (priority={prio}, size={len(group)}): "
                f"MST={mst_time:.1f}s -> MST APPROXIMATION (size > 5)"
            )
            curr = mst_stops[-1]
            continue
        lp_order, lp_time = lp_check_group(curr, group, get_dist, speed, mst_time)
        lp_checked_groups += 1
        if lp_order is not None and lp_time < mst_time - 1e-6:
            lp_improved += 1
            saved_sec = mst_time - lp_time
            gap_pct = 0.0
            if lp_time > 0:
                gap_pct = (saved_sec / lp_time) * 100.0
            total_saved_sec += saved_sec
            total_gap_pct += gap_pct
            print(
                f"  Group {g_idx} (priority={prio}, size={len(group)}): "
                f"MST={mst_time:.1f}s vs LP={lp_time:.1f}s -> LP saved {saved_sec:.1f}s ({gap_pct:.1f}% gap)"
            )
            curr = lp_order[-1]
        else:
            mst_optimal += 1
            print(
                f"  Group {g_idx} (priority={prio}, size={len(group)}): "
                f"MST={mst_time:.1f}s -> MST ALREADY OPTIMAL!"
            )
            curr = mst_stops[-1]
    plan = plan_delivery_order(batch, get_dist, landmarks_path=landmarks_path, speed_mps=speed)
    route = route_delivery_stops(road_graph, plan["start_stop"], plan["route_stops"])
    plan = plan_delivery_order(batch, get_dist, landmarks_path=landmarks_path, speed_mps=speed)
    route = route_delivery_stops(road_graph, plan["start_stop"], plan["route_stops"])
    ok = True
    if len(plan["route_stops"]) != len(batch) + 1:
        print(f"  Error: missing stops in Trial {i}")
        ok = False
    if not route["reachable"]:
        print(f"  Error: unreachable path in Trial {i}")
        ok = False
    if abs(plan["total_distance"] - route["total_cost"]) > 0.01:
        print(f"  Error: distance mismatch in Trial {i}")
        ok = False
    if ok:
        print(
            f"  [PASS] Full Pipeline: dist={plan['total_distance']:.1f}m | "
            f"trip={plan['total_time'] / 60:.2f}min"
        )
opt_rate = 0.0
if lp_checked_groups > 0:
    opt_rate = (mst_optimal / lp_checked_groups) * 100.0
avg_gap = 0.0
if lp_improved > 0:
    avg_gap = total_gap_pct / lp_improved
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
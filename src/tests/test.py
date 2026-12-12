import json
import math
import random
import sys
import time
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

def animate_dijkstra_route(nodes, graph, route_result, route_stops=None, interval_ms=30):
    fig, ax = plt.subplots(figsize=(13, 10))
    drawn = HashTable()
    for neighbors in graph.values():
        for v, distance, name, geometry, sid in neighbors:
            if drawn.get(sid) is not None:
                continue
            drawn.put(sid, True)
            lats = [p[0] for p in geometry]
            lons = [p[1] for p in geometry]
            ax.plot(lons, lats, color="#cbd5e1", linewidth=1.0, alpha=0.8, zorder=1)
    node_lats = [p[0] for p in nodes.values()]
    node_lons = [p[1] for p in nodes.values()]
    ax.scatter(node_lons, node_lats, color="#94a3b8", s=9, alpha=0.5, zorder=2)
    legs = route_result.get("legs", [])
    if not legs:
        plt.show()
        return
    step_size = 0.00018
    path_lats = []
    path_lons = []
    stop_frames = []
    for leg_idx, leg in enumerate(legs):
        leg_path = leg.get("path", [])
        leg_points = []
        for i in range(len(leg_path) - 1):
            u = leg_path[i]
            v = leg_path[i + 1]
            geom = _find_segment_geometry(graph, u, v)
            if geom and len(geom) >= 2:
                seg_pts = geom
            elif u in nodes and v in nodes:
                seg_pts = [nodes[u], nodes[v]]
            else:
                continue
            for p in seg_pts:
                if not leg_points or leg_points[-1] != p:
                    leg_points.append(p)
        for i in range(len(leg_points) - 1):
            add_segment(leg_points[i], leg_points[i + 1], step_size, path_lats, path_lons)
        if leg_points:
            path_lats.append(leg_points[-1][0])
            path_lons.append(leg_points[-1][1])
        to_node = leg.get("to_node")
        home_info = None
        priority = None
        if route_stops and leg_idx < len(route_stops):
            home_info = get_home_info(route_stops[leg_idx])
            priority = route_stops[leg_idx].get("priority")
        if home_info and to_node in nodes:
            h_lat, h_lon, h_name = home_info
            add_segment(nodes[to_node], (h_lat, h_lon), step_size, path_lats, path_lons)
            path_lats.append(h_lat)
            path_lons.append(h_lon)
            stop_frames.append({
                "frame": len(path_lats) - 1,
                "order_id": leg.get("order_id"),
                "priority": priority,
                "lat": h_lat,
                "lon": h_lon,
                "name": h_name,
            })
            if leg_idx < len(legs) - 1:
                add_segment((h_lat, h_lon), nodes[to_node], step_size, path_lats, path_lons)
        else:
            n_lat, n_lon = nodes[to_node] if to_node in nodes else (path_lats[-1], path_lons[-1])
            stop_frames.append({
                "frame": len(path_lats) - 1,
                "order_id": leg.get("order_id"),
                "priority": priority,
                "lat": n_lat,
                "lon": n_lon,
                "name": f"Node {to_node}",
            })
    first_node = legs[0]["from_node"]
    if first_node in nodes:
        s_lat, s_lon = nodes[first_node]
        ax.scatter([s_lon], [s_lat], marker="o", color="#2563eb", edgecolors="black", s=140, label="Start", zorder=6)
        ax.annotate("START", (s_lon, s_lat), textcoords="offset points", xytext=(6, 6), fontsize=8.5, fontweight="bold", color="#1e3a8a", zorder=8)
    for idx, (leg, info) in enumerate(zip(legs, stop_frames), start=1):
        to_node = leg["to_node"]
        if to_node in nodes:
            n_lat, n_lon = nodes[to_node]
            ax.plot([info["lon"], n_lon], [info["lat"], n_lat], color="#ea580c", linestyle="--", linewidth=1.2, zorder=3)
        short_name = info["name"].split(" - ")[0].replace("Customer Home ", "")
        if info["order_id"] is None:
            label_text = f"#{idx} {short_name} (Return)"
        else:
            ax.scatter(
                [info["lon"]], [info["lat"]],
                marker="*", color="#f59e0b", edgecolors="black", linewidths=0.7, s=170,
                label="Customer Home (Pending)" if idx == 1 else None, zorder=6
            )
            label_text = f"#{idx} {short_name} (Order {info['order_id']} | P{info['priority']})"
        ax.annotate(
            label_text,
            (info["lon"], info["lat"]), textcoords="offset points", xytext=(6, 4),
            fontsize=8, fontweight="bold", color="#78350f", zorder=8
        )
    trail_line, = ax.plot([], [], color="#dc2626", linewidth=2.6, label="Traced Route", zorder=4)
    delivered_dots, = ax.plot([], [], linestyle="None", marker="*", color="#16a34a", markeredgecolor="black", markersize=14, label="Delivered", zorder=7)
    driver_dot, = ax.plot([], [], marker="o", color="#2563eb", markeredgecolor="white", markeredgewidth=1.8, markersize=11, label="Driver (Live)", zorder=9)
    ax.legend(loc="upper left", frameon=True)
    ax.axis("equal")
    ax.axis("off")
    total_orders = sum(1 for info in stop_frames if info["order_id"] is not None)
    title_text = ax.set_title("Live Delivery | Starting...", fontsize=12, fontweight="bold", pad=12)
    def update(frame):
        trail_line.set_data(path_lons[:frame + 1], path_lats[:frame + 1])
        driver_dot.set_data([path_lons[frame]], [path_lats[frame]])
        deliv_lons = []
        deliv_lats = []
        current_target = None
        for idx, info in enumerate(stop_frames, start=1):
            if frame >= info["frame"]:
                if info["order_id"] is not None:
                    deliv_lats.append(info["lat"])
                    deliv_lons.append(info["lon"])
            elif current_target is None:
                current_target = (idx, info["order_id"], info["priority"])
        delivered_dots.set_data(deliv_lons, deliv_lats)
        if current_target is not None:
            if current_target[1] is None:
                title_text.set_text(f"Live Delivery | Returning to Gad Restaurant | Delivered: {len(deliv_lons)}/{total_orders}")
            else:
                title_text.set_text(f"Live Delivery | Heading to Stop #{current_target[0]} (Order {current_target[1]} | P{current_target[2]}) | Delivered: {len(deliv_lons)}/{total_orders}")
        else:
            title_text.set_text(f"Delivery Complete! All {total_orders} orders delivered & returned to Hub.")
        return trail_line, delivered_dots, driver_dot, title_text
    anim = FuncAnimation(fig, update, frames=len(path_lats), interval=interval_ms, repeat=False)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.show()
    return anim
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
total_saved_sec = 0.0
last_plan = None
last_route = None
for t in range(1, trials + 1):
    batch = random.sample(pending, min(batch_size, len(pending)))
    ids_str = [o["order_id"] for o in batch]
    prios_str = [o["priority"] for o in batch]
    print(f"\n--- Trial {t}/{trials} | Orders={ids_str} | Raw Priorities={prios_str} ---")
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
        lp_order, lp_time = lp_check_group(curr, group, get_dist, speed, mst_time)
        total_groups += 1
        if lp_order is not None and lp_time < mst_time - 1e-6:
            lp_better += 1
            saved_sec = mst_time - lp_time
            total_saved_sec += saved_sec
            print(
                f"  Group {g_idx} (priority={group[0]['priority']}, size={len(group)}): "
                f"MST={mst_time:.1f}s vs LP={lp_time:.1f}s -> LP saved {saved_sec:.1f}s ({saved_sec / 60:.2f} min)"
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
    assert len(plan["route_stops"]) == len(batch) + 1, "Missing stops!"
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
print(f"MST was already optimal : {mst_ok} / {total_groups}")
print(f"LP improved on MST : {lp_better} / {total_groups}")
if lp_better > 0:
    print(f"Total time saved by LP : {total_saved_sec:.1f}s ({total_saved_sec / 60:.2f} min)")
print("=" * 65)
# animate_dijkstra_route(nodes, raw_graph, last_route, last_plan["route_stops"], interval_ms=30)
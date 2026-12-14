import json
import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.graph import (
    apply_existing_roads_directions,
    load_geojson_graph,
    load_landmarks,
    plot_dijkstra_route,
)
from src.navigation.Dijkstra import route_delivery_stops
from src.navigation.directed_graph import DirectedEdge, DirectedGraph
from src.new_graph import add_candidate_roads_to_graph, load_candidate_roads


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_node_coords(node_id, locations_path="data/processed/locations.json"):
    with open(PROJECT_ROOT / locations_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, dict):
        info = data.get(str(node_id), data.get(node_id))
        if isinstance(info, dict):
            return info.get("lat"), info.get("lon")
    elif isinstance(data, list):
        for item in data:
            if item.get("id") == node_id or item.get("node_id") == node_id:
                return item.get("lat"), item.get("lon")
    return None, None


def run_report(label, g, start_stop, route_stops, include_target_dist=True):
    res = route_delivery_stops(g, start_stop, route_stops)
    total_with_target = 0.0

    print(f"\n================ {label} ================")
    for idx, leg in enumerate(res["legs"]):
        stop = route_stops[idx]
        target = stop.get("target")
        road_cost = leg["cost"]

        target_dist = 0.0
        if target and target.get("lat") is not None and target.get("lon") is not None:
            n_lat, n_lon = get_node_coords(stop["node_id"])
            if n_lat is not None and n_lon is not None:
                target_dist = haversine_m(n_lat, n_lon, target["lat"], target["lon"])

        leg_total = road_cost + target_dist if include_target_dist else road_cost
        total_with_target += leg_total

        roads = []
        for e in leg["edges"]:
            r_name = e.road_name if hasattr(e, "road_name") else None
            if r_name and (not roads or roads[-1] != r_name):
                roads.append(r_name)

        print(f"=== Order {leg['order_id']} ===")
        print("Path:", leg["path"])
        print("Roads:", roads)
        print(f"Road cost: {road_cost:.2f}")
        print(f"Target dist: {target_dist:.2f}")
        print(f"Added to total? {'Yes' if include_target_dist else 'No'} -> Leg total: {leg_total:.2f}")

    print("\nFull path:", res["full_path"])
    print(f"Total road cost: {res['total_cost']:.2f}")
    print(f"Total with target: {total_with_target:.2f}")
    return res, total_with_target


g_old = DirectedGraph()
g_old.load_from_files(
    str(PROJECT_ROOT / "data/processed/locations.json"),
    str(PROJECT_ROOT / "data/processed/existing_roads.json"),
    str(PROJECT_ROOT / "data/processed/landmarks.json"),
)

candidate_roads = load_candidate_roads(str(PROJECT_ROOT / "data/processed/candidate_roads.json"))
g_future = DirectedGraph()
g_future.load_from_files(
    str(PROJECT_ROOT / "data/processed/locations.json"),
    str(PROJECT_ROOT / "data/processed/existing_roads.json"),
    str(PROJECT_ROOT / "data/processed/landmarks.json"),
)
for road in candidate_roads:
    edge = DirectedEdge(
        road["from"],
        road["to"],
        road["weight"],
        road["name"],
    )
    g_future.add_edge(edge)

start_stop = {"node_id": 213}
route_stops = [
    {
        "order_id": 101,
        "priority": 1,
        "node_id": 119,
        "target": {
            "id": 49,
            "name": "Customer Home #44 - East Corridor North Villa 2",
            "type": "home",
            "lat": 30.00115,
            "lon": 31.4207,
        },
    },
    {
        "order_id": 102,
        "priority": 2,
        "node_id": 19,
        "target": None,
    },
]

include_target_dist = True
speed_mps = 10.0

res_old, total_old = run_report("OLD GRAPH (Existing Roads)", g_old, start_stop, route_stops, include_target_dist)
res_future, total_future = run_report("FUTURE GRAPH (+ Candidate Roads)", g_future, start_stop, route_stops, include_target_dist)

road_saved = res_old["total_cost"] - res_future["total_cost"]
total_saved = total_old - total_future
saved_pct = (road_saved / res_old["total_cost"] * 100.0) if res_old["total_cost"] > 0 else 0.0
time_saved_sec = road_saved / speed_mps

print("\n=== Time & Distance Savings Summary ===")
print(f"Road distance saved : {road_saved:.2f} m ({saved_pct:.2f}%)")
print(f"Total distance saved: {total_saved:.2f} m")
if road_saved > 0:
    print(f"Saved time? Yes -> Saved {time_saved_sec:.2f} sec ({time_saved_sec / 60.0:.2f} min @ {speed_mps} m/s)")
elif road_saved < 0:
    print(f"Saved time? No -> Extra {abs(time_saved_sec):.2f} sec")
else:
    print("Saved time? No -> Same route cost (0.00 sec saved)")

nodes, geo_graph = load_geojson_graph()
base_graph = apply_existing_roads_directions(
    geo_graph, roads_path=str(PROJECT_ROOT / "data/processed/existing_roads.json")
)
future_visual_graph, _ = add_candidate_roads_to_graph(
    nodes, base_graph, candidate_roads=candidate_roads
)
landmarks = load_landmarks(filepath=str(PROJECT_ROOT / "data/processed/landmarks.json"))
plot_dijkstra_route(
    nodes, future_visual_graph, res_future, route_stops=route_stops, landmarks=landmarks
)
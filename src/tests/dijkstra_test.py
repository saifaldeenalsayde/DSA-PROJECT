import json
import math
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.graph import apply_existing_roads_directions, load_geojson_graph, load_landmarks, plot_dijkstra_route
from src.navigation.directed_graph import DirectedGraph
from src.navigation.Dijkstra import route_delivery_stops

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def get_node_coords(node_id, locations_path="data/processed/locations.json"):
    with open(locations_path, "r", encoding="utf-8") as f:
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

g = DirectedGraph()
g.load_from_files(
    "data/processed/locations.json",
    "data/processed/existing_roads.json",
    "data/processed/landmarks.json",
)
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
res = route_delivery_stops(g, start_stop, route_stops)
include_target_dist = True
total_with_target = 0.0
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
nodes, geo_graph = load_geojson_graph()
graph = apply_existing_roads_directions(geo_graph)
landmarks = load_landmarks()
plot_dijkstra_route(nodes, graph, res, route_stops=route_stops, landmarks=landmarks)
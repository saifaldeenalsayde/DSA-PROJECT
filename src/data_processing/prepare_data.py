import json
import math
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.graph import load_geojson_graph
from src.core.stack_queue import Stack

speed_mps = 10
def compute_travel_time(distance_m, speed_mps=speed_mps):
    return round(distance_m / speed_mps, 2)

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def build_adj(node_ids, edges):
    adj = {}
    for n in node_ids:
        adj[n] = []
    for edge in edges:
        u = edge["from"]
        v = edge["to"]
        if u in adj and v in adj:
            adj[u].append(v)
    return adj

def dfs_reachable(adj, start):
    marked = {}
    stack = Stack()
    stack.push(start)
    marked[start] = True
    while not stack.is_empty():
        v = stack.pop()
        for w in adj[v]:
            if not marked.get(w, False):
                marked[w] = True
                stack.push(w)
    return marked

def find_closest_pair(nodes, group_a, group_b):
    best_u = None
    best_v = None
    best_dist = float("inf")
    for u in group_a:
        for v in group_b:
            dist = haversine_m(
                nodes[u]["lat"], nodes[u]["lon"],
                nodes[v]["lat"], nodes[v]["lon"],
            )
            if dist < best_dist:
                best_dist = dist
                best_u = u
                best_v = v
    return best_u, best_v, best_dist

def make_edge(edge_id, u, v, dist):
    w = round(dist, 2)
    return {
        "id": edge_id,
        "from": u,
        "to": v,
        "weight": w,
        "time": compute_travel_time(w),
        "oneway": True,
    }

def make_all_nodes_reachable(locations, existing_roads):
    if len(locations) == 0:
        return 0
    nodes = {}
    node_ids = []
    for item in locations:
        nodes[item["id"]] = item
        node_ids.append(item["id"])
    max_id = -1
    for road in existing_roads:
        eid = road.get("id", -1)
        if isinstance(eid, int) and eid > max_id:
            max_id = eid
    next_id = max_id + 1
    added = 0
    start_node = node_ids[0]
    while True:
        adj = build_adj(node_ids, existing_roads)
        reachable = dfs_reachable(adj, start_node)
        reached = [n for n in node_ids if reachable.get(n, False)]
        not_reached = [n for n in node_ids if not reachable.get(n, False)]
        if len(not_reached) == 0:
            break
        u, v, dist = find_closest_pair(nodes, reached, not_reached)
        existing_roads.append(make_edge(next_id, u, v, dist))
        next_id += 1
        added += 1
    while True:
        adj = build_adj(node_ids, existing_roads)
        can_return = []
        cannot_return = []
        for n in node_ids:
            if dfs_reachable(adj, n).get(start_node, False):
                can_return.append(n)
            else:
                cannot_return.append(n)
        if len(cannot_return) == 0:
            break
        u, v, dist = find_closest_pair(nodes, cannot_return, can_return)
        existing_roads.append(make_edge(next_id, u, v, dist))
        next_id += 1
        added += 1
    return added

def export_processed_data(
    geojson_path="data/raw/tagamoa.geojson",
    output_dir="data/processed",
):
    nodes, graph = load_geojson_graph(geojson_path)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    locations = []
    valid_ids = set()
    for node_id in sorted(nodes.keys()):
        lat, lon = nodes[node_id]
        locations.append({
            "id": node_id,
            "name": f"Intersection_{node_id}",
            "lat": lat,
            "lon": lon,
        })
        valid_ids.add(node_id)
    existing_roads = []
    seen_segments = set()
    invalid_roads = 0
    for u, neighbors in graph.items():
        for v, distance, street_name, _geometry, sid in neighbors:
            if u not in valid_ids or v not in valid_ids:
                invalid_roads += 1
                continue
            if sid in seen_segments:
                continue
            seen_segments.add(sid)
            existing_roads.append({
                "id": sid,
                "from": u,
                "to": v,
                "weight": distance,
                "time": compute_travel_time(distance),
                "name": street_name,
                "oneway": True,
            })
    added_edges = make_all_nodes_reachable(locations, existing_roads)
    locations_file = out_path / "locations.json"
    roads_file = out_path / "existing_roads.json"
    with open(locations_file, "w", encoding="utf-8") as f:
        json.dump(locations, f, indent=2, ensure_ascii=False)
    with open(roads_file, "w", encoding="utf-8") as f:
        json.dump(existing_roads, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(locations)} locations -> {locations_file}")
    print(f"Saved {len(existing_roads)} roads -> {roads_file}")
    print(f"Added edges for reachability: {added_edges}")
    print(f"Invalid roads skipped: {invalid_roads}")
if __name__ == "__main__":
    export_processed_data()
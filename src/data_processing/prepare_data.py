import json
import math
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.graph import load_geojson_graph
from src.core.sorting import merge_sort
from src.navigation.traversals import DFSPaths  
class _Edge:
    def __init__(self, to_node):
        self._to = to_node
    def to_vertex(self):
        return self._to
class SimpleGraph:
    def __init__(self, node_ids, edges):
        self.adj = {n: [] for n in node_ids}
        for edge in edges:
            self.add_edge(edge["from"], edge["to"])
    def add_edge(self, u, v):
        if u in self.adj and v in self.adj:
            self.adj[u].append(_Edge(v))
    def get_neighbors(self, v):
        return self.adj.get(v, [])

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def find_reverse_road(existing_roads, from_group, to_group):
    from_set = set(from_group)
    to_set = set(to_group)
    best = None
    for road in existing_roads:
        if road["from"] in to_set and road["to"] in from_set:
            if best is None or road["weight"] < best["weight"]:
                best = road
    return best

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

def make_edge(edge_id, u, v, weight, name=""):
    return {
        "id": edge_id,
        "from": u,
        "to": v,
        "weight": round(weight, 2),
        "name": name,
        "oneway": True,
    }

def is_missing_name(name):
    if not name:
        return True
    return str(name).strip().lower() in ("", "unnamed street", "n/a")

def fix_road_names(existing_roads):
    node_streets = {}
    pair_names = {}
    for road in existing_roads:
        name = road.get("name", "")
        if not is_missing_name(name):
            u, v = road["from"], road["to"]
            pair_names[(u, v)] = name
            node_streets.setdefault(u, set()).add(name)
            node_streets.setdefault(v, set()).add(name)
    local_counter = 1
    for road in existing_roads:
        if not is_missing_name(road.get("name")):
            continue
        u, v = road["from"], road["to"]
        if (v, u) in pair_names:
            road["name"] = pair_names[(v, u)]
            continue
        u_names = list(node_streets.get(u, set()))
        v_names = list(node_streets.get(v, set()))
        merge_sort(u_names)
        merge_sort(v_names)
        common = []
        for name_u in u_names:
            for name_v in v_names:
                if name_u == name_v:
                    common.append(name_u)
                    break
        if common:
            road["name"] = common[0]
        elif u_names:
            road["name"] = f"{u_names[0]} - Side St"
        elif v_names:
            road["name"] = f"{v_names[0]} - Side St"
        else:
            road["name"] = f"Local Street {local_counter}"
            local_counter += 1

def make_all_nodes_reachable(locations, existing_roads):
    if len(locations) == 0:
        return 0, 0
    nodes = {}
    node_ids = []
    for item in locations:
        nodes[item["id"]] = item
        node_ids.append(item["id"])
    next_id = len(existing_roads)
    reverse_edges_added = 0
    bridge_edges_added = 0
    graph = SimpleGraph(node_ids, existing_roads)
    start_node = node_ids[0]
    best_reach = 0
    for n in node_ids:
        count = len(DFSPaths(graph, n).visit_order)
        if count > best_reach:
            best_reach = count
            start_node = n
    while True:
        dfs = DFSPaths(graph, start_node)
        reached = [n for n in node_ids if dfs.has_path_to(n)]
        not_reached = [n for n in node_ids if not dfs.has_path_to(n)]
        if len(not_reached) == 0:
            break
        rev = find_reverse_road(existing_roads, reached, not_reached)
        if rev is not None:
            existing_roads.append(
                make_edge(next_id, rev["to"], rev["from"], rev["weight"], rev["name"])
            )
            graph.add_edge(rev["to"], rev["from"])
            reverse_edges_added += 1
        else:
            u, v, dist = find_closest_pair(nodes, reached, not_reached)
            existing_roads.append(make_edge(next_id, u, v, dist))
            graph.add_edge(u, v)
            bridge_edges_added += 1
        next_id += 1
    while True:
        can_return = []
        cannot_return = []
        for n in node_ids:
            if DFSPaths(graph, n).has_path_to(start_node):
                can_return.append(n)
            else:
                cannot_return.append(n)
        if len(cannot_return) == 0:
            break
        rev = find_reverse_road(existing_roads, cannot_return, can_return)
        if rev is not None:
            existing_roads.append(
                make_edge(next_id, rev["to"], rev["from"], rev["weight"], rev["name"])
            )
            graph.add_edge(rev["to"], rev["from"])
            reverse_edges_added += 1
        else:
            u, v, dist = find_closest_pair(nodes, cannot_return, can_return)
            existing_roads.append(make_edge(next_id, u, v, dist))
            graph.add_edge(u, v)
            bridge_edges_added += 1
        next_id += 1
    return reverse_edges_added, bridge_edges_added
def export_processed_data(
    geojson_path="data/raw/tagamoa.geojson",
    output_dir="data/processed",
):
    nodes, graph = load_geojson_graph(geojson_path)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    node_keys = list(nodes.keys())
    merge_sort(node_keys)
    locations = []
    valid_ids = set()
    for node_id in node_keys:
        lat, lon = nodes[node_id]
        locations.append({
            "id": node_id,
            "name": f"Intersection_{node_id}",
            "lat": lat,
            "lon": lon,
        })
        valid_ids.add(node_id)
    graph_keys = list(graph.keys())
    merge_sort(graph_keys)
    existing_roads = []
    seen_edges = set()
    skipped_segments = 0
    edge_id = 0
    for u in graph_keys:
        for v, distance, street_name, _geometry, _sid in graph[u]:
            if u not in valid_ids or v not in valid_ids or u == v:
                skipped_segments += 1
                continue
            if (u, v) in seen_edges:
                continue
            seen_edges.add((u, v))
            existing_roads.append(make_edge(edge_id, u, v, distance, street_name))
            edge_id += 1
    reverse_edges_added, bridge_edges_added = make_all_nodes_reachable(
        locations, existing_roads
    )
    fix_road_names(existing_roads)
    locations_file = out_path / "locations.json"
    roads_file = out_path / "existing_roads.json"
    with open(locations_file, "w", encoding="utf-8") as f:
        json.dump(locations, f, indent=2, ensure_ascii=False)
    with open(roads_file, "w", encoding="utf-8") as f:
        json.dump(existing_roads, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(locations)} intersections (nodes) -> {locations_file}")
    print(f"Saved {len(existing_roads)} directed road segments (edges) -> {roads_file}")
    print(f"One-way roads opened in reverse for reachability: {reverse_edges_added}")
    print(f"Bridge connectors added between disconnected components: {bridge_edges_added}")
    print(f"Skipped self-loop or missing-node segments: {skipped_segments}")

if __name__ == "__main__":
    export_processed_data()
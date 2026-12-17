import json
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

def make_edge(edge_id, u, v, weight, name=""):
    return {
        "id": edge_id,
        "from": u,
        "to": v,
        "weight": round(weight, 2),
        "name": name,
        "oneway": True,
    }

def find_reverse_road(existing_roads, from_group, to_group):
    from_set = set(from_group)
    to_set = set(to_group)
    best = None
    for road in existing_roads:
        if road["from"] in to_set and road["to"] in from_set:
            if best is None or road["weight"] < best["weight"]:
                best = road
    return best

def is_missing_name(name):
    return not name or str(name).strip().lower() in ("", "unnamed street", "n/a")

def fix_road_names(existing_roads):
    pair_names = {}
    node_streets = {}
    for road in existing_roads:
        name = road.get("name", "")
        if not is_missing_name(name):
            u, v = road["from"], road["to"]
            pair_names[(u, v)] = name
            node_streets.setdefault(u, []).append(name)
            node_streets.setdefault(v, []).append(name)
    counter = 1
    for road in existing_roads:
        if not is_missing_name(road.get("name")):
            continue
        u, v = road["from"], road["to"]
        u_names = node_streets.get(u, [])
        v_names = node_streets.get(v, [])
        common = [n for n in u_names if n in v_names]
        if (v, u) in pair_names:
            road["name"] = pair_names[(v, u)]
        elif common:
            road["name"] = common[0]
        elif u_names:
            road["name"] = f"{u_names[0]} - Side St"
        elif v_names:
            road["name"] = f"{v_names[0]} - Side St"
        else:
            road["name"] = f"Local Street {counter}"
            counter += 1

def make_all_nodes_reachable(locations, existing_roads):
    if not locations:
        return 0
    node_ids = [loc["id"] for loc in locations]
    graph = SimpleGraph(node_ids, existing_roads)
    start_node = node_ids[0]
    added = 0
    while True:
        dfs = DFSPaths(graph, start_node)
        reached = []
        not_reached = []
        for n in node_ids:
            if dfs.has_path_to(n):
                reached.append(n)
            else:
                not_reached.append(n)
        if not not_reached:
            break
        rev = find_reverse_road(existing_roads, reached, not_reached)
        if rev is None:
            break
        existing_roads.append(
            make_edge(len(existing_roads), rev["to"], rev["from"], rev["weight"], rev["name"])
        )
        graph.add_edge(rev["to"], rev["from"])
        added += 1
    while True:
        can_return = []
        cannot_return = []
        for n in node_ids:
            if DFSPaths(graph, n).has_path_to(start_node):
                can_return.append(n)
            else:
                cannot_return.append(n)
        if not cannot_return:
            break
        rev = find_reverse_road(existing_roads, cannot_return, can_return)
        if rev is None:
            break
        existing_roads.append(
            make_edge(len(existing_roads), rev["to"], rev["from"], rev["weight"], rev["name"])
        )
        graph.add_edge(rev["to"], rev["from"])
        added += 1
    return added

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
    for node_id in node_keys:
        lat, lon = nodes[node_id]
        locations.append({
            "id": node_id,
            "name": f"Intersection_{node_id}",
            "lat": lat,
            "lon": lon,
        })
    graph_keys = list(graph.keys())
    merge_sort(graph_keys)
    existing_roads = []
    seen_edges = set()
    for u in graph_keys:
        for v, distance, street_name, _geometry, _sid in graph[u]:
            if u not in nodes or v not in nodes or u == v:
                continue
            if (u, v) in seen_edges:
                continue
            seen_edges.add((u, v))
            existing_roads.append(
                make_edge(len(existing_roads), u, v, distance, street_name)
            )
    added = make_all_nodes_reachable(locations, existing_roads)
    fix_road_names(existing_roads)
    with open(out_path / "locations.json", "w", encoding="utf-8") as f:
        json.dump(locations, f, indent=2, ensure_ascii=False)
    with open(out_path / "existing_roads.json", "w", encoding="utf-8") as f:
        json.dump(existing_roads, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(locations)} nodes and {len(existing_roads)} roads (reversed: {added})")

if __name__ == "__main__":
    export_processed_data()
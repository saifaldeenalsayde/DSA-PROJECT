import json
import math
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.graph import load_geojson_graph
from src.core.stack_queue import Stack
from src.core.sorting import merge_sort

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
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
    reversed_count = 0
    connector_count = 0
    adj = build_adj(node_ids, existing_roads)
    start_node = node_ids[0]
    best_reach = 0
    for n in node_ids:
        count = len(dfs_reachable(adj, n))
        if count > best_reach:
            best_reach = count
            start_node = n
    while True:
        adj = build_adj(node_ids, existing_roads)
        reachable = dfs_reachable(adj, start_node)
        reached = [n for n in node_ids if reachable.get(n, False)]
        not_reached = [n for n in node_ids if not reachable.get(n, False)]
        if len(not_reached) == 0:
            break
        rev = find_reverse_road(existing_roads, reached, not_reached)
        if rev is not None:
            existing_roads.append(
                make_edge(next_id, rev["to"], rev["from"], rev["weight"], rev["name"])
            )
            reversed_count += 1
        else:
            u, v, dist = find_closest_pair(nodes, reached, not_reached)
            existing_roads.append(make_edge(next_id, u, v, dist))
            connector_count += 1
        next_id += 1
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
        rev = find_reverse_road(existing_roads, cannot_return, can_return)
        if rev is not None:
            existing_roads.append(
                make_edge(next_id, rev["to"], rev["from"], rev["weight"], rev["name"])
            )
            reversed_count += 1
        else:
            u, v, dist = find_closest_pair(nodes, cannot_return, can_return)
            existing_roads.append(make_edge(next_id, u, v, dist))
            connector_count += 1
        next_id += 1
    return reversed_count, connector_count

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
    invalid_roads = 0
    edge_id = 0
    for u in graph_keys:
        for v, distance, street_name, _geometry, _sid in graph[u]:
            if u not in valid_ids or v not in valid_ids or u == v:
                invalid_roads += 1
                continue
            if (u, v) in seen_edges:
                continue
            seen_edges.add((u, v))
            existing_roads.append(make_edge(edge_id, u, v, distance, street_name))
            edge_id += 1
    reversed_count, connector_count = make_all_nodes_reachable(locations, existing_roads)
    fix_road_names(existing_roads)
    locations_file = out_path / "locations.json"
    roads_file = out_path / "existing_roads.json"
    with open(locations_file, "w", encoding="utf-8") as f:
        json.dump(locations, f, indent=2, ensure_ascii=False)
    with open(roads_file, "w", encoding="utf-8") as f:
        json.dump(existing_roads, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(locations)} locations -> {locations_file}")
    print(f"Saved {len(existing_roads)} roads -> {roads_file}")
    print(f"Dead-end roads made two-way: {reversed_count}")
    print(f"Island connectors added: {connector_count}")
    print(f"Invalid roads skipped: {invalid_roads}")

if __name__ == "__main__":
    export_processed_data()

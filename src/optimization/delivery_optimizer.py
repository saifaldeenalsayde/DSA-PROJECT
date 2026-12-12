import json
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.sorting import merge_sort
from src.core.hash_table import HashTable
from src.navigation.Dijkstra import DijkstraPaths
from src.optimization.weighted_graph import build_stops_graph
from src.optimization.mst import LazyPrimMST, mst_visit_order
from src.optimization.lp_checker import calc_stops_time, lp_check_group

def make_distance_fn(road_graph):
    cache = HashTable()
    def get_distance(u, v):
        if u == v:
            return 0.0
        paths = cache.get(u)
        if paths is None:
            paths = DijkstraPaths(road_graph, u)
            cache.put(u, paths)
        return paths.dist_to.get(v, float("inf"))
    return get_distance

def load_landmarks_by_name(landmarks_path):
    with open(landmarks_path, "r", encoding="utf-8") as f:
        landmarks = json.load(f)
    landmarks_table = HashTable()
    for place in landmarks:
        landmarks_table.put(place["name"], place)
    return landmarks_table

def required_format(stop, landmarks_table):
    name = stop.get("name")
    place = landmarks_table.get(name) if name else None
    if place is not None:
        node_id = place["nearest_node_id"]
        if place.get("snap_distance_m", 0) > 0:
            target = {
                "id": place["id"],
                "name": place["name"],
                "type": place.get("type", place.get("category")),
                "lat": place["lat"],
                "lon": place["lon"],
            }
        else:
            target = None
    else:
        node_id = stop.get("node_id")
        target = None
    return {
        "order_id": stop.get("order_id", stop.get("id")),
        "priority": stop.get("priority", 0),
        "node_id": node_id,
        "target": target,
    }

def sort_orders_by_priority(orders):
    already_sorted = True
    for i in range(len(orders) - 1):
        if orders[i]["priority"] > orders[i + 1]["priority"]:
            already_sorted = False
            break
    if already_sorted:
        return list(orders)
    temp = []
    for i in range(len(orders)):
        temp.append((orders[i]["priority"], i, orders[i]))
    res = merge_sort(temp)
    if res is not None:
        temp = res
    sorted_orders = []
    for item in temp:
        sorted_orders.append(item[2])
    return sorted_orders

def group_by_priority(sorted_orders):
    groups = []
    if len(sorted_orders) == 0:
        return groups
    current_group = [sorted_orders[0]]
    current_priority = sorted_orders[0]["priority"]
    for i in range(1, len(sorted_orders)):
        order = sorted_orders[i]
        if order["priority"] == current_priority:
            current_group.append(order)
        else:
            groups.append(current_group)
            current_group = [order]
            current_priority = order["priority"]
    groups.append(current_group)
    return groups

def plan_delivery_order(orders, get_distance, landmarks_path="data/processed/landmarks.json", speed_mps=10.0, return_to_start=True):
    if len(orders) == 0:
        return {
            "start_stop": None,
            "route_stops": [],
            "total_distance": 0.0,
            "total_time": 0.0,
        }
    landmarks_table = load_landmarks_by_name(landmarks_path)
    start_stop_dict = {"name": "Gad Restaurant - Fifth Settlement"}
    formatted_start = required_format(start_stop_dict, landmarks_table)
    formatted_orders = [required_format(order, landmarks_table) for order in orders]
    sorted_orders = sort_orders_by_priority(formatted_orders)
    priority_groups = group_by_priority(sorted_orders)
    final_route = [formatted_start]
    current_stop = formatted_start
    for group in priority_groups:
        if len(group) == 1:
            final_route.append(group[0])
            current_stop = group[0]
        else:
            stops = [current_stop] + group
            graph = build_stops_graph(stops, get_distance)
            mst = LazyPrimMST(graph)
            visit_indices = mst_visit_order(mst.edges(), graph.V(), start=0)
            mst_group_stops = []
            for index in visit_indices:
                if index != 0:
                    mst_group_stops.append(stops[index])
            mst_time = calc_stops_time([current_stop] + mst_group_stops, get_distance, speed_mps)
            lp_order, lp_time = lp_check_group(current_stop, group, get_distance, speed_mps, mst_time)
            if lp_order is not None and lp_time < mst_time:
                chosen_stops = lp_order
            else:
                chosen_stops = mst_group_stops
            for stop in chosen_stops:
                final_route.append(stop)
            current_stop = final_route[-1]
    if return_to_start:
        final_route.append(formatted_start)
    total_distance = 0.0
    for i in range(len(final_route) - 1):
        u = final_route[i]["node_id"]
        v = final_route[i + 1]["node_id"]
        total_distance += get_distance(u, v)
    total_time = total_distance / speed_mps
    ordered_stops = final_route[1:]
    return {
        "start_stop": formatted_start,
        "route_stops": ordered_stops,
        "total_distance": total_distance,
        "total_time": total_time,
    }
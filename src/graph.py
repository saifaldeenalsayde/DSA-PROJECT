import json
import math
import sys
from pathlib import Path
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.core.hash_table import HashTable
from src.core.sorting import merge_sort

def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def coordinate_key(lon, lat):
    return (round(lat, 6), round(lon, 6))

def load_geojson_graph(filepath=None):
    if filepath is None:
        filepath = PROJECT_ROOT / "data" / "raw" / "tagamoa.geojson"
    with open(filepath, "r", encoding="utf-8") as file:
        data = json.load(file)
    roads = []
    connections = HashTable()
    roads_at_point = HashTable()
    all_points = []
    non_car_ways = (
        "footway",
        "pedestrian",
        "cycleway",
        "steps",
        "path",
        "bridleway",
        "corridor",
    )
    for road_id, feature in enumerate(data["features"]):
        geometry = feature.get("geometry")
        if not geometry or geometry["type"] != "LineString":
            continue
        properties = feature.get("properties") or {}
        highway_type = str(properties.get("highway", "")).strip().lower()
        if highway_type in non_car_ways:
            continue
        coordinates = geometry["coordinates"]
        if len(coordinates) < 2:
            continue
        road_name = (
            properties.get("name:en")
            or properties.get("name")
            or "Unnamed Street"
        )
        one_way = str(properties.get("oneway", "no")).strip().lower()
        road = {
            "id": road_id,
            "coordinates": coordinates,
            "name": road_name,
            "oneway": one_way,
        }
        roads.append(road)
        for lon, lat in coordinates:
            point = coordinate_key(lon, lat)
            road_ids = roads_at_point.get(point)
            if road_ids is None:
                road_ids = []
                roads_at_point.put(point, road_ids)
                all_points.append(point)
            if road_id not in road_ids:
                road_ids.append(road_id)
        for i in range(len(coordinates) - 1):
            lon1, lat1 = coordinates[i]
            lon2, lat2 = coordinates[i + 1]
            point1 = coordinate_key(lon1, lat1)
            point2 = coordinate_key(lon2, lat2)
            if point1 == point2:
                continue
            nbrs1 = connections.get(point1)
            if nbrs1 is None:
                nbrs1 = []
                connections.put(point1, nbrs1)
            if point2 not in nbrs1:
                nbrs1.append(point2)
            nbrs2 = connections.get(point2)
            if nbrs2 is None:
                nbrs2 = []
                connections.put(point2, nbrs2)
            if point1 not in nbrs2:
                nbrs2.append(point1)
    junctions = []
    for point in all_points:
        neighbors = connections.get(point)
        if neighbors is None:
            continue
        connection_count = len(neighbors)
        road_count = len(roads_at_point.get(point))
        if connection_count != 2 or road_count > 1:
            junctions.append(point)
    merge_sort(junctions)
    nodes = junctions
    coord_to_id = HashTable()
    id_to_coord = {}
    graph = {}
    for node_id in range(len(nodes)):
        point = nodes[node_id]
        coord_to_id.put(point, node_id)
        id_to_coord[node_id] = point
        graph[node_id] = []
    segment_id = 0
    for road in roads:
        coordinates = road["coordinates"]
        junction_indices = []
        for i, (lon, lat) in enumerate(coordinates):
            point = coordinate_key(lon, lat)
            if coord_to_id.get(point) is not None:
                junction_indices.append(i)
        for i in range(len(junction_indices) - 1):
            start = junction_indices[i]
            end = junction_indices[i + 1]
            road_section = coordinates[start:end + 1]
            if len(road_section) < 2:
                continue
            start_lon, start_lat = road_section[0]
            end_lon, end_lat = road_section[-1]
            start_point = coordinate_key(start_lon, start_lat)
            end_point = coordinate_key(end_lon, end_lat)
            u = coord_to_id.get(start_point)
            v = coord_to_id.get(end_point)
            if u == v:
                continue
            distance = 0
            for j in range(len(road_section) - 1):
                lon1, lat1 = road_section[j]
                lon2, lat2 = road_section[j + 1]
                distance += haversine_m(lat1, lon1, lat2, lon2)
            geometry = [(lat, lon) for lon, lat in road_section]
            edge = (v, round(distance, 2), road["name"], geometry, segment_id)
            if road["oneway"] == "-1":
                reverse_geometry = list(reversed(geometry))
                graph[v].append((
                    u,
                    round(distance, 2),
                    road["name"],
                    reverse_geometry,
                    segment_id,
                ))
            else:
                graph[u].append(edge)
                if road["oneway"] not in ("yes", "1", "true"):
                    graph[v].append((
                        u,
                        round(distance, 2),
                        road["name"],
                        list(reversed(geometry)),
                        segment_id,
                    ))
            segment_id += 1
    return id_to_coord, graph

def apply_existing_roads_directions(geo_graph, roads_path=None):
    if roads_path is None:
        roads_path = PROJECT_ROOT / "data" / "processed" / "existing_roads.json"
    with open(roads_path, "r", encoding="utf-8") as file:
        roads_data = json.load(file)
    allowed_dirs = HashTable()
    for road in roads_data:
        u = road["from"]
        v = road["to"]
        allowed_dirs.put((u, v), True)
        if not road.get("oneway", True):
            allowed_dirs.put((v, u), True)
    new_graph = {node_id: [] for node_id in geo_graph}
    seen_sids = HashTable()
    for u, neighbors in geo_graph.items():
        for v, distance, name, geometry, sid in neighbors:
            if seen_sids.get(sid) is not None:
                continue
            seen_sids.put(sid, True)
            if allowed_dirs.get((u, v)) is not None:
                new_graph[u].append((v, distance, name, geometry, sid))
            if allowed_dirs.get((v, u)) is not None:
                new_graph[v].append((u, distance, name, list(reversed(geometry)), sid))
    return new_graph

def load_landmarks(filepath=None):
    if filepath is None:
        filepath = PROJECT_ROOT / "data" / "processed" / "landmarks.json"
    with open(filepath, "r", encoding="utf-8") as file:
        return json.load(file)

def point_at_ratio(geometry, ratio):
    if len(geometry) == 1:
        return geometry[0]
    cum_dists = [0.0]
    for i in range(len(geometry) - 1):
        lat1, lon1 = geometry[i]
        lat2, lon2 = geometry[i + 1]
        cum_dists.append(cum_dists[-1] + math.hypot(lon2 - lon1, lat2 - lat1))
    total = cum_dists[-1]
    if total == 0:
        return geometry[0]
    target = total * ratio
    for i in range(len(cum_dists) - 1):
        if cum_dists[i] <= target <= cum_dists[i + 1]:
            seg_len = cum_dists[i + 1] - cum_dists[i]
            t = 0.0 if seg_len == 0 else (target - cum_dists[i]) / seg_len
            lat = geometry[i][0] + t * (geometry[i + 1][0] - geometry[i][0])
            lon = geometry[i][1] + t * (geometry[i + 1][1] - geometry[i][1])
            return (lat, lon)
    return geometry[-1]

def _short_landmark_label(name, category):
    label = name.split(" - ")[0]
    if category == "home":
        return label.replace("Customer Home ", "")
    for word in (
        "Fifth Settlement ",
        "New Cairo ",
        "International ",
        " Restaurant",
        " Gas Station",
        " Supermarket",
        " Pharmacy",
        " Mosque",
        " Cafe",
        " Market",
        " Mall",
    ):
        label = label.replace(word, "")
    return label.strip()

def plot_graph(nodes, graph, landmarks=None):
    fig, ax = plt.subplots(figsize=(13, 10))
    sid_counts = HashTable()
    for neighbors in graph.values():
        for _v, _distance, _name, _geometry, sid in neighbors:
            count = sid_counts.get(sid)
            if count is None:
                sid_counts.put(sid, 1)
            else:
                sid_counts.put(sid, count + 1)
    drawn_segments = HashTable()
    oneway_labeled = False
    twoway_labeled = False
    for neighbors in graph.values():
        for v, distance, name, geometry, sid in neighbors:
            if drawn_segments.get(sid) is not None:
                continue
            drawn_segments.put(sid, True)
            is_twoway = sid_counts.get(sid) > 1
            latitudes = [point[0] for point in geometry]
            longitudes = [point[1] for point in geometry]
            if is_twoway:
                line_color = "#93c5fd"
                arrow_color = "#2563eb"
                arrow_style = "<|-|>"
                line_width = 1.3
                p_start = point_at_ratio(geometry, 0.40)
                p_end = point_at_ratio(geometry, 0.60)
                label = "Two-Way Road (↔)" if not twoway_labeled else None
                twoway_labeled = True
            else:
                line_color = "#1d4ed8"
                arrow_color = "#1e3a8a"
                arrow_style = "-|>"
                line_width = 1.6
                p_start = point_at_ratio(geometry, 0.45)
                p_end = point_at_ratio(geometry, 0.55)
                label = "One-Way Road (→)" if not oneway_labeled else None
                oneway_labeled = True
            ax.plot(
                longitudes,
                latitudes,
                color=line_color,
                linewidth=line_width,
                label=label,
                zorder=1,
            )
            ax.annotate(
                "",
                xy=(p_end[1], p_end[0]),
                xytext=(p_start[1], p_start[0]),
                arrowprops=dict(
                    arrowstyle=arrow_style,
                    color=arrow_color,
                    lw=0.9,
                    mutation_scale=8,
                    shrinkA=0,
                    shrinkB=0,
                ),
                zorder=2,
            )
    latitudes = [point[0] for point in nodes.values()]
    longitudes = [point[1] for point in nodes.values()]
    ax.scatter(
        longitudes,
        latitudes,
        color="red",
        s=10,
        alpha=0.6,
        label="Intersections",
        zorder=3,
    )
    if landmarks:
        category_styles = {
            "home":        {"marker": "^", "color": "#16a34a", "size": 70,  "label": "Customer Home"},
            "restaurant":  {"marker": "s", "color": "#ea580c", "size": 95,  "label": "Restaurant"},
            "cafe":        {"marker": "o", "color": "#f97316", "size": 85,  "label": "Cafe"},
            "mall":        {"marker": "D", "color": "#9333ea", "size": 100, "label": "Mall"},
            "supermarket": {"marker": "h", "color": "#2563eb", "size": 105, "label": "Supermarket"},
            "mosque":      {"marker": "*", "color": "#eab308", "size": 180, "label": "Mosque"},
            "hospital":    {"marker": "P", "color": "#dc2626", "size": 125, "label": "Medical Center"},
            "pharmacy":    {"marker": "P", "color": "#0d9488", "size": 105, "label": "Pharmacy"},
            "school":      {"marker": "p", "color": "#4f46e5", "size": 110, "label": "School"},
            "bank":        {"marker": "H", "color": "#1d4ed8", "size": 110, "label": "Bank"},
            "park":        {"marker": "d", "color": "#15803d", "size": 105, "label": "Park"},
            "gas_station": {"marker": "v", "color": "#0284c7", "size": 95,  "label": "Gas Station"},
            "club":        {"marker": "X", "color": "#0891b2", "size": 105, "label": "Sports Club"},
            "landmark":    {"marker": "*", "color": "#f59e0b", "size": 165, "label": "Landmark"},
        }
        grouped = HashTable()
        categories = []
        for place in landmarks:
            cat = str(place.get("category", "landmark")).strip().lower()
            name_low = place.get("name", "").lower()
            if cat == "landmark" and ("mosque" in name_low or "masjid" in name_low):
                cat = "mosque"
            places_list = grouped.get(cat)
            if places_list is None:
                places_list = []
                grouped.put(cat, places_list)
                categories.append(cat)
            places_list.append(place)
        for place in landmarks:
            node_id = place.get("nearest_node_id")
            if node_id in nodes:
                n_lat, n_lon = nodes[node_id]
                ax.plot(
                    [place["lon"], n_lon],
                    [place["lat"], n_lat],
                    color="#94a3b8",
                    linestyle="--",
                    linewidth=0.8,
                    zorder=4,
                )
        for category in categories:
            places = grouped.get(category)
            style = category_styles.get(
                category,
                {"marker": "o", "color": "#334155", "size": 75, "label": category.replace("_", " ").title()},
            )
            lons = [p["lon"] for p in places]
            lats = [p["lat"] for p in places]
            ax.scatter(
                lons,
                lats,
                marker=style["marker"],
                color=style["color"],
                edgecolors="black",
                linewidths=0.6,
                s=style["size"],
                label=style["label"],
                zorder=6,
            )
            for p in places:
                short_label = _short_landmark_label(p["name"], category)
                ax.annotate(
                    short_label,
                    (p["lon"], p["lat"]),
                    textcoords="offset points",
                    xytext=(3, 3),
                    fontsize=5.8 if category != "home" else 5.5,
                    fontweight="semibold" if category != "home" else "normal",
                    color="#0f172a",
                    zorder=7,
                )
    ax.set_title("Tagamoa Road Network & Landmarks")
    ax.legend(loc="upper left", frameon=True, fontsize=8, markerscale=0.85)
    ax.axis("equal")
    ax.axis("off")
    plt.tight_layout()
    plt.show()

def _find_segment_geometry(graph, u, v):
    neighbors = graph.get(u, [])
    for item in neighbors:
        dst = item[0]
        geom = item[3]
        if dst == v and geom:
            return geom
    return None


def plot_dijkstra_route(nodes, graph, route_result, route_stops=None, landmarks=None):
    fig, ax = plt.subplots(figsize=(13, 10))
    sid_counts = HashTable()
    for neighbors in graph.values():
        for _v, _distance, _name, _geometry, sid in neighbors:
            count = sid_counts.get(sid)
            if count is None:
                sid_counts.put(sid, 1)
            else:
                sid_counts.put(sid, count + 1)
    drawn_segments = HashTable()
    for neighbors in graph.values():
        for v, distance, name, geometry, sid in neighbors:
            if drawn_segments.get(sid) is not None:
                continue
            drawn_segments.put(sid, True)
            lats = [p[0] for p in geometry]
            lons = [p[1] for p in geometry]
            ax.plot(lons, lats, color="#cbd5e1", linewidth=1.0, alpha=0.8, zorder=1)
    node_lats = [p[0] for p in nodes.values()]
    node_lons = [p[1] for p in nodes.values()]
    ax.scatter(node_lons, node_lats, color="#94a3b8", s=9, alpha=0.55, zorder=2)
    legs = route_result.get("legs", [])
    route_labeled = False
    arrow_labeled = False
    for leg in legs:
        leg_path = leg.get("path", [])
        for i in range(len(leg_path) - 1):
            u = leg_path[i]
            v = leg_path[i + 1]
            geom = _find_segment_geometry(graph, u, v)
            if geom and len(geom) >= 2:
                r_lats = [p[0] for p in geom]
                r_lons = [p[1] for p in geom]
                ax.plot(
                    r_lons,
                    r_lats,
                    color="#dc2626",
                    linewidth=2.8,
                    label="Dijkstra Route" if not route_labeled else None,
                    zorder=4,
                )
                route_labeled = True
                p_start = point_at_ratio(geom, 0.30)
                p_end = point_at_ratio(geom, 0.70)
                ax.annotate(
                    "",
                    xy=(p_end[1], p_end[0]),
                    xytext=(p_start[1], p_start[0]),
                    arrowprops=dict(
                        arrowstyle="-|>",
                        color="#7f1d1d",
                        lw=1.5,
                        mutation_scale=12,
                        shrinkA=0,
                        shrinkB=0,
                    ),
                    label="Road Direction" if not arrow_labeled else None,
                    zorder=5,
                )
                arrow_labeled = True
            elif u in nodes and v in nodes:
                u_lat, u_lon = nodes[u]
                v_lat, v_lon = nodes[v]
                ax.plot(
                    [u_lon, v_lon],
                    [u_lat, v_lat],
                    color="#dc2626",
                    linewidth=2.5,
                    label="Dijkstra Route" if not route_labeled else None,
                    zorder=4,
                )
                route_labeled = True
                ax.annotate(
                    "",
                    xy=(v_lon, v_lat),
                    xytext=(u_lon, u_lat),
                    arrowprops=dict(
                        arrowstyle="-|>",
                        color="#7f1d1d",
                        lw=1.4,
                        mutation_scale=11,
                        shrinkA=0,
                        shrinkB=0,
                    ),
                    zorder=5,
                )
    if legs:
        first_node = legs[0]["from_node"]
        if first_node in nodes:
            s_lat, s_lon = nodes[first_node]
            ax.scatter(
                [s_lon],
                [s_lat],
                marker="o",
                color="#2563eb",
                edgecolors="black",
                linewidths=1.0,
                s=140,
                label="Start Point",
                zorder=7,
            )
            ax.annotate(
                f"1) START (Node {first_node})",
                (s_lon, s_lat),
                textcoords="offset points",
                xytext=(6, 6),
                fontsize=8.5,
                fontweight="bold",
                color="#1e3a8a",
                zorder=8,
            )
        for idx, leg in enumerate(legs, start=1):
            to_node = leg["to_node"]
            if to_node not in nodes:
                continue
            t_lat, t_lon = nodes[to_node]
            ax.scatter(
                [t_lon],
                [t_lat],
                marker="s",
                color="#16a34a",
                edgecolors="black",
                linewidths=1.0,
                s=120,
                label="Delivery Stops" if idx == 1 else None,
                zorder=7,
            )
            order_id = leg.get("order_id")
            ax.annotate(
                f"{idx + 1}) Stop #{idx} (Order {order_id} -> Node {to_node})",
                (t_lon, t_lat),
                textcoords="offset points",
                xytext=(6, -10),
                fontsize=8.5,
                fontweight="bold",
                color="#14532d",
                zorder=8,
            )
    if route_stops:
        for stop in route_stops:
            target = stop.get("target")
            if target and target.get("lat") is not None and target.get("lon") is not None:
                n_id = stop.get("node_id")
                if n_id in nodes:
                    n_lat, n_lon = nodes[n_id]
                    ax.plot(
                        [target["lon"], n_lon],
                        [target["lat"], n_lat],
                        color="#ea580c",
                        linestyle="--",
                        linewidth=1.3,
                        zorder=6,
                    )
                ax.scatter(
                    [target["lon"]],
                    [target["lat"]],
                    marker="*",
                    color="#f59e0b",
                    edgecolors="black",
                    linewidths=0.8,
                    s=170,
                    zorder=8,
                )
                ax.annotate(
                    f"Target: {target.get('name', 'Target')}",
                    (target["lon"], target["lat"]),
                    textcoords="offset points",
                    xytext=(6, 4),
                    fontsize=8,
                    color="#9a3412",
                    zorder=9,
                )
    ax.set_title("Dijkstra Directions & Stop Sequence")
    ax.legend(loc="upper left", frameon=True)
    ax.axis("equal")
    ax.axis("off")
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    nodes, geo_graph = load_geojson_graph()
    graph = apply_existing_roads_directions(geo_graph)
    landmarks = load_landmarks()
    directed_edges = sum(len(neighbors) for neighbors in graph.values())
    print("Nodes:", len(nodes))
    print("Directed edges:", directed_edges)
    print("Landmarks:", len(landmarks))
    plot_graph(nodes, graph, landmarks)
import json
import math
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt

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
        project_dir = Path(__file__).resolve().parent.parent
        filepath = project_dir / "data" / "raw" / "tagamoa.geojson"
    with open(filepath, "r", encoding="utf-8") as file:
        data = json.load(file)
    roads = []
    connections = defaultdict(set)
    roads_at_point = defaultdict(set)
    NON_CAR_HIGHWAYS = {
        "footway",
        "pedestrian",
        "cycleway",
        "steps",
        "path",
        "bridleway",
        "corridor",
    }

    for road_id, feature in enumerate(data["features"]):
        geometry = feature.get("geometry")
        if not geometry or geometry["type"] != "LineString":
            continue
        properties = feature.get("properties") or {}
        highway_type = str(properties.get("highway", "")).strip().lower()
        if highway_type in NON_CAR_HIGHWAYS:
            continue
        coordinates = geometry["coordinates"]
        if len(coordinates) < 2:
            continue
        road_name = (
            properties.get("name:en")
            or properties.get("name")
            or "Unnamed Street"
        )
        one_way = properties.get("oneway", "no")
        road = {
            "id": road_id,
            "coordinates": coordinates,
            "name": road_name,
            "oneway": one_way
        }
        roads.append(road)
        for lon, lat in coordinates:
            point = coordinate_key(lon, lat)
            roads_at_point[point].add(road_id)
        for i in range(len(coordinates) - 1):
            lon1, lat1 = coordinates[i]
            lon2, lat2 = coordinates[i + 1]
            point1 = coordinate_key(lon1, lat1)
            point2 = coordinate_key(lon2, lat2)
            if point1 == point2:
                continue
            connections[point1].add(point2)
            connections[point2].add(point1)
    junctions = set()
    for point, neighbors in connections.items():
        connection_count = len(neighbors)
        road_count = len(roads_at_point[point])
        if connection_count != 2 or road_count > 1:
            junctions.add(point)
    nodes = sorted(junctions)
    coord_to_id = {
        point: node_id
        for node_id, point in enumerate(nodes)
    }
    id_to_coord = {
        node_id: point
        for node_id, point in enumerate(nodes)
    }
    graph = defaultdict(list)
    segment_id = 0
    for road in roads:
        coordinates = road["coordinates"]
        junction_indices = []
        for i, (lon, lat) in enumerate(coordinates):
            point = coordinate_key(lon, lat)
            if point in coord_to_id:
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
            u = coord_to_id[start_point]
            v = coord_to_id[end_point]
            if u == v:
                continue
            distance = 0
            for j in range(len(road_section) - 1):
                lon1, lat1 = road_section[j]
                lon2, lat2 = road_section[j + 1]
                distance += haversine_m(
                    lat1, lon1, lat2, lon2
                )
            geometry = [
                (lat, lon)
                for lon, lat in road_section
            ]
            edge = (
                v,
                round(distance, 2),
                road["name"],
                geometry,
                segment_id
            )
            if road["oneway"] == "-1":
                reverse_geometry = list(reversed(geometry))
                graph[v].append((
                    u,
                    round(distance, 2),
                    road["name"],
                    reverse_geometry,
                    segment_id
                ))
            else:
                graph[u].append(edge)
                if road["oneway"] not in ("yes", "1", "true"):
                    graph[v].append((
                        u,
                        round(distance, 2),
                        road["name"],
                        list(reversed(geometry)),
                        segment_id
                    ))
            segment_id += 1
    return id_to_coord, graph

def load_landmarks(filepath=None):
    if filepath is None:
        project_dir = Path(__file__).resolve().parent.parent
        filepath = project_dir / "data" / "processed" / "landmarks.json"
    with open(filepath, "r", encoding="utf-8") as file:
        return json.load(file)

def plot_graph(nodes, graph, landmarks=None):
    plt.figure(figsize=(13, 10))
    drawn_segments = set()
    for neighbors in graph.values():
        for v, distance, name, geometry, sid in neighbors:
            if sid in drawn_segments:
                continue
            drawn_segments.add(sid)
            latitudes = [point[0] for point in geometry]
            longitudes = [point[1] for point in geometry]
            plt.plot(
                longitudes,
                latitudes,
                color="#93c5fd",
                linewidth=1.2,
                zorder=1,
            )

    latitudes = [point[0] for point in nodes.values()]
    longitudes = [point[1] for point in nodes.values()]
    plt.scatter(
        longitudes,
        latitudes,
        color="red",
        s=10,
        alpha=0.6,
        label="Intersections",
        zorder=2,
    )

    if landmarks:
        category_styles = {
            "home":       {"marker": "^", "color": "#16a34a", "size": 75,  "label": "Customer Home"},
            "restaurant": {"marker": "s", "color": "#ea580c", "size": 95,  "label": "Restaurant"},
            "mall":       {"marker": "D", "color": "#9333ea", "size": 100, "label": "Mall"},
            "landmark":   {"marker": "*", "color": "#eab308", "size": 180, "label": "Mosque / Landmark"},
        }

        grouped = defaultdict(list)
        for place in landmarks:
            grouped[place["category"]].append(place)

        for place in landmarks:
            node_id = place.get("nearest_node_id")
            if node_id in nodes:
                n_lat, n_lon = nodes[node_id]
                plt.plot(
                    [place["lon"], n_lon],
                    [place["lat"], n_lat],
                    color="#94a3b8",
                    linestyle="--",
                    linewidth=0.8,
                    zorder=3,
                )
        for category, places in grouped.items():
            style = category_styles.get(
                category,
                {"marker": "o", "color": "black", "size": 70, "label": category.title()},
            )
            lons = [p["lon"] for p in places]
            lats = [p["lat"] for p in places]
            plt.scatter(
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
                short_label = p["name"].split(" - ")[0]
                if category == "home":
                    short_label = short_label.replace("Customer Home ", "")
                plt.annotate(
                    short_label,
                    (p["lon"], p["lat"]),
                    textcoords="offset points",
                    xytext=(5, 4),
                    fontsize=7.5,
                    color="#0f172a",
                    zorder=7,
                )

    plt.title("Tagamoa Road Network & Landmarks")
    plt.legend(loc="upper left", frameon=True)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    nodes, graph = load_geojson_graph()
    landmarks = load_landmarks()
    directed_edges = sum(len(neighbors) for neighbors in graph.values())
    print("Nodes:", len(nodes))
    print("Directed edges:", directed_edges)
    print("Landmarks:", len(landmarks))
    plot_graph(nodes, graph, landmarks)

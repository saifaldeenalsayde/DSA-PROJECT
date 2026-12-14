import json
import math
import sys
from pathlib import Path
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.hash_table import HashTable
from src.graph import (
    _short_landmark_label,
    apply_existing_roads_directions,
    haversine_m,
    load_geojson_graph,
    load_landmarks,
    point_at_ratio,
)

def load_candidate_roads(filepath=None):
    if filepath is None:
        filepath = PROJECT_ROOT / "data" / "processed" / "candidate_roads.json"
    with open(filepath, "r", encoding="utf-8") as file:
        return json.load(file)

def add_candidate_roads_to_graph(nodes, graph, candidate_roads=None):
    if candidate_roads is None:
        candidate_roads = load_candidate_roads()
    updated_graph = {node_id: list(neighbors) for node_id, neighbors in graph.items()}
    existing_sids = set()
    for neighbors in updated_graph.values():
        for item in neighbors:
            existing_sids.add(item[4])
    next_sid = (max(existing_sids) + 1) if existing_sids else 100000
    candidate_sids = set()
    for road in candidate_roads:
        u = road["from"]
        v = road["to"]
        if u not in nodes or v not in nodes:
            continue
        u_lat, u_lon = nodes[u]
        v_lat, v_lon = nodes[v]
        weight = road.get("weight")
        if weight is None:
            weight = round(haversine_m(u_lat, u_lon, v_lat, v_lon), 2)
        else:
            weight = round(float(weight), 2)
        name = road.get("name", "Candidate Road")
        is_oneway = bool(road.get("oneway", False))
        geom_forward = [(u_lat, u_lon), (v_lat, v_lon)]
        sid_forward = road.get("id", next_sid)
        if sid_forward in existing_sids:
            sid_forward = next_sid
        next_sid = max(next_sid, sid_forward) + 1
        existing_sids.add(sid_forward)
        candidate_sids.add(sid_forward)
        updated_graph.setdefault(u, []).append((v, weight, name, geom_forward, sid_forward))
        if not is_oneway:
            geom_reverse = [(v_lat, v_lon), (u_lat, u_lon)]
            sid_reverse = next_sid
            next_sid += 1
            existing_sids.add(sid_reverse)
            candidate_sids.add(sid_reverse)
            updated_graph.setdefault(v, []).append((u, weight, name, geom_reverse, sid_reverse))
    return updated_graph, candidate_sids

def plot_future_graph(nodes, graph, candidate_sids, landmarks=None):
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
    candidate_labeled = False
    for u, neighbors in graph.items():
        for v, distance, name, geometry, sid in neighbors:
            if drawn_segments.get(sid) is not None:
                continue
            drawn_segments.put(sid, True)
            is_candidate = sid in candidate_sids
            is_twoway = sid_counts.get(sid) > 1
            latitudes = [point[0] for point in geometry]
            longitudes = [point[1] for point in geometry]
            if is_candidate:
                line_color = "#059669"
                arrow_color = "#064e3b"
                arrow_style = "<|-|>" if is_twoway else "-|>"
                line_width = 2.6
                linestyle = "--"
                p_start = point_at_ratio(geometry, 0.35)
                p_end = point_at_ratio(geometry, 0.65)
                label = "Candidate New Road" if not candidate_labeled else None
                candidate_labeled = True
            elif is_twoway:
                line_color = "#93c5fd"
                arrow_color = "#2563eb"
                arrow_style = "<|-|>"
                line_width = 1.3
                linestyle = "-"
                p_start = point_at_ratio(geometry, 0.40)
                p_end = point_at_ratio(geometry, 0.60)
                label = "Two-Way Road (↔)" if not twoway_labeled else None
                twoway_labeled = True
            else:
                line_color = "#1d4ed8"
                arrow_color = "#1e3a8a"
                arrow_style = "-|>"
                line_width = 1.6
                linestyle = "-"
                p_start = point_at_ratio(geometry, 0.45)
                p_end = point_at_ratio(geometry, 0.55)
                label = "One-Way Road (→)" if not oneway_labeled else None
                oneway_labeled = True
            ax.plot(
                longitudes,
                latitudes,
                color=line_color,
                linestyle=linestyle,
                linewidth=line_width,
                label=label,
                zorder=3 if is_candidate else 1,
            )
            ax.annotate(
                "",
                xy=(p_end[1], p_end[0]),
                xytext=(p_start[1], p_start[0]),
                arrowprops=dict(
                    arrowstyle=arrow_style,
                    color=arrow_color,
                    lw=1.2 if is_candidate else 0.9,
                    mutation_scale=10 if is_candidate else 8,
                    shrinkA=0,
                    shrinkB=0,
                ),
                zorder=4 if is_candidate else 2,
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
        zorder=5,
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
                    zorder=6,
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
                zorder=7,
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
                    zorder=8,
                )
    ax.set_title("Tagamoa Road Network + Future Candidate Roads")
    ax.legend(loc="upper left", frameon=True, fontsize=8, markerscale=0.85)
    ax.axis("equal")
    ax.axis("off")
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    nodes, geo_graph = load_geojson_graph()
    base_graph = apply_existing_roads_directions(geo_graph)
    future_graph, candidate_sids = add_candidate_roads_to_graph(nodes, base_graph)
    landmarks = load_landmarks()
    directed_edges = sum(len(neighbors) for neighbors in future_graph.values())
    print("Nodes:", len(nodes))
    print("Directed edges (with candidate roads):", directed_edges)
    print("Candidate road segments added:", len(candidate_sids))
    print("Landmarks:", len(landmarks))
    plot_future_graph(nodes, future_graph, candidate_sids, landmarks)
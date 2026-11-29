import json
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.graph import get_distance, load_geojson_graph

cost_per_meter = 3000
def _is_oneway(raw_oneway) -> bool:
    if isinstance(raw_oneway, bool):
        return raw_oneway
    if raw_oneway is None:
        return False
    val = str(raw_oneway).strip().lower()
    return val in ("yes", "1", "true", "-1")

def build_candidate_roads(
    locations: list[dict],
    existing_pairs: set[tuple[int, int]] | None = None,
    min_dist: float = 50.0,
    max_dist: float = 300.0,
    cost_per_meter: float = cost_per_meter,
) -> dict:
    if existing_pairs is None:
        existing_pairs = set()
    candidate_roads = []
    road_id = 0
    for i in range(len(locations)):
        for j in range(i + 1, len(locations)):
            loc1 = locations[i]
            loc2 = locations[j]
            u = loc1["id"]
            v = loc2["id"]
            if (u, v) in existing_pairs or (v, u) in existing_pairs:
                continue
            dist = get_distance(loc1["lat"], loc1["lon"], loc2["lat"], loc2["lon"])
            if min_dist <= dist <= max_dist:
                rounded_dist = round(dist, 2)
                cost = round(rounded_dist * cost_per_meter, 2)
                candidate_roads.append({
                    "road_id": road_id,
                    "u": u,
                    "v": v,
                    "distance_m": rounded_dist,
                    "cost": cost,
                })
                road_id += 1
    return {
        "metadata": {
            "data_type": "simulated_candidate_roads",
            "cost_assumption": f"distance_meters * {int(cost_per_meter)} EGP/meter",
            "distance_range_m": [min_dist, max_dist],
        },
        "roads": candidate_roads,
    }

def export_processed_data(
    geojson_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> None:
    if geojson_path is None:
        geojson_path = PROJECT_ROOT / "data" / "raw" / "tagamoa.geojson"
    if output_dir is None:
        output_dir = PROJECT_ROOT / "data" / "processed"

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
    existing_pairs = set()
    seen_segments = set()
    invalid_roads = 0
    outgoing_by_sid = {}
    for u, neighbors in graph.items():
        for v, distance, street_name, _geometry, sid in neighbors:
            if u not in valid_ids or v not in valid_ids:
                invalid_roads += 1
                continue
            existing_pairs.add((u, v))
            outgoing_by_sid.setdefault(sid, []).append((u, v, distance, street_name))

    for sid, items in outgoing_by_sid.items():
        if sid in seen_segments:
            continue
        seen_segments.add(sid)
        u, v, distance, street_name = items[0]
        is_two_way = any(other_u == v and other_v == u for other_u, other_v, _, _ in items)
        existing_roads.append({
            "id": sid,
            "from": u,
            "to": v,
            "weight": distance,
            "name": street_name,
            "oneway": not is_two_way,
        })
    candidate_payload = build_candidate_roads(locations, existing_pairs=existing_pairs)
    locations_file = out_path / "locations.json"
    roads_file = out_path / "existing_roads.json"
    candidates_file = out_path / "candidate_roads.json"
    with open(locations_file, "w", encoding="utf-8") as f:
        json.dump(locations, f, indent=2, ensure_ascii=False)
    with open(roads_file, "w", encoding="utf-8") as f:
        json.dump(existing_roads, f, indent=2, ensure_ascii=False)
    with open(candidates_file, "w", encoding="utf-8") as f:
        json.dump(candidate_payload, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(locations)} locations -> {locations_file}")
    print(f"Saved {len(existing_roads)} roads -> {roads_file}")
    print(f"Saved {len(candidate_payload['roads'])} candidate roads -> {candidates_file}")
    print(f"Invalid roads skipped: {invalid_roads}")

if __name__ == "__main__":
    export_processed_data()
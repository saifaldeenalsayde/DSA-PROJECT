import html
import json
import math
import sys
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.graph import load_geojson_graph, apply_existing_roads_directions, _find_segment_geometry
from src.optimization.delivery_optimizer import make_distance_fn, plan_delivery_order
from src.navigation.Dijkstra import route_delivery_stops
from src.delivery.orders_management import OrderManager, load_next_pending_batch_from_file, save_orders_file
from src.core.symbol_table import BinarySearchST
from src.core.hash_table import HashTable
from src.core.sorting import merge_sort

LANDMARKS_PATH = PROJECT_ROOT / "data" / "processed" / "landmarks.json"
ORDERS_PATH = PROJECT_ROOT / "data" / "processed" / "orders.json"
ROADS_PATH = PROJECT_ROOT / "data" / "processed" / "existing_roads.json"
HUB_NAME = "Gad Restaurant - Fifth Settlement"
SPEED_MPS = 10.0

VEHICLE_LIMITS = {
    "car": 16,
    "motorcycle": 5,
}
VEHICLE_LABELS = {
    "car": "Car",
    "motorcycle": "Motorcycle",
}

CATEGORY_LABELS = {
    "mall": "Mall",
    "restaurant": "Restaurant",
    "cafe": "Cafe",
    "mosque": "Mosque",
    "hospital": "Medical Center",
    "pharmacy": "Pharmacy",
    "school": "School",
    "bank": "Bank",
    "park": "Park",
    "gas_station": "Gas Station",
    "supermarket": "Supermarket",
    "club": "Sports Club",
    "landmark": "Landmark",
    "home": "Customer Home",
}

st.set_page_config(page_title="City Navigator", page_icon="🧭", layout="wide", initial_sidebar_state="collapsed")


class RoadEdge:
    def __init__(self, u, v, weight):
        self.u = u
        self.v = v
        self.weight = weight

    def from_vertex(self):
        return self.u

    def to_vertex(self):
        return self.v


class RoadGraph:
    def __init__(self, graph_dict):
        self.adj = {}
        for u, neighbors in graph_dict.items():
            self.adj[u] = [RoadEdge(u, v, dist) for v, dist, _, _, _ in neighbors]

    def get_neighbors(self, node_id):
        return self.adj.get(node_id, [])


def _find_nearest_node(lat, lon, nodes):
    best_id, best_d = None, float("inf")
    cos_lat = math.cos(math.radians(lat))
    for nid, (nlat, nlon) in nodes.items():
        d = (nlat - lat) ** 2 + ((nlon - lon) * cos_lat) ** 2
        if d < best_d:
            best_d, best_id = d, nid
    return best_id


def _resolve_nearest_node(place, nodes):
    for key in ("nearest_node_id", "nearest_node"):
        nid = place.get(key)
        if nid in nodes:
            return nid
    return _find_nearest_node(place["lat"], place["lon"], nodes)


@st.cache_resource
def load_city_engine(landmarks_sig):
    nodes, geo_graph = load_geojson_graph()
    raw_graph = apply_existing_roads_directions(geo_graph)
    road_graph = RoadGraph(raw_graph)
    get_dist = make_distance_fn(road_graph)

    with open(LANDMARKS_PATH, "r", encoding="utf-8") as f:
        landmarks = json.load(f)

    fixed_names = {}
    if ROADS_PATH.exists():
        with open(ROADS_PATH, "r", encoding="utf-8") as f:
            for r in json.load(f):
                fixed_names[(r["from"], r["to"])] = r.get("name", "")

    landmarks_by_name = {p["name"]: p for p in landmarks}
    customer_homes = sorted([p["name"] for p in landmarks if p["name"].startswith("Customer Home")])

    map_places = []
    navigable_landmarks = []

    for p in landmarks:
        name = p["name"]
        low = name.lower()
        raw_cat = (p.get("category") or p.get("type") or "").strip().lower()
        is_home = name.startswith("Customer Home") or raw_cat == "home"
        is_hub = (name == HUB_NAME)
        is_mosque = (raw_cat == "mosque" or "mosque" in low or "masjid" in low)

        if is_hub:
            kind = "hub"
            display_type = "Delivery Hub"
        elif is_home:
            kind = "home"
            display_type = "Customer Home"
        elif is_mosque:
            kind = "mosque"
            display_type = "Mosque"
        elif raw_cat in CATEGORY_LABELS:
            kind = raw_cat
            display_type = CATEGORY_LABELS[raw_cat]
        else:
            kind = "landmark"
            display_type = p.get("type", p.get("category", "Landmark"))

        nn_id = _resolve_nearest_node(p, nodes)
        nn_pt = [round(nodes[nn_id][0], 5), round(nodes[nn_id][1], 5)] if nn_id in nodes else None
        has_snap = bool(nn_pt and (abs(p["lat"] - nn_pt[0]) > 1e-5 or abs(p["lon"] - nn_pt[1]) > 1e-5))

        place_item = {
            "name": name,
            "type": display_type,
            "kind": kind,
            "lat": round(p["lat"], 5),
            "lon": round(p["lon"], 5),
            "nearest_node": nn_id,
            "nearest_pt": nn_pt if has_snap else None,
        }
        map_places.append(place_item)

        if not is_home and nn_id in nodes:
            navigable_landmarks.append({
                "name": name,
                "type": display_type,
                "kind": kind,
                "lat": round(p["lat"], 5),
                "lon": round(p["lon"], 5),
                "nearest_node": nn_id,
            })

    navigable_landmarks.sort(key=lambda x: (0 if x["name"] == HUB_NAME else 1, x["name"].lower()))

    landmarks_hash = HashTable()
    for item in navigable_landmarks:
        landmarks_hash.put(item["name"], item)

    seen = set()
    road_segments = []
    min_lat, max_lat = float("inf"), float("-inf")
    min_lon, max_lon = float("inf"), float("-inf")

    for u, neighbors in raw_graph.items():
        for v, dist, name, geom, sid in neighbors:
            if sid in seen or not geom or len(geom) < 2:
                continue
            seen.add(sid)
            fixed_name = fixed_names.get((u, v)) or fixed_names.get((v, u)) or name or ""
            pts = [[round(p[0], 5), round(p[1], 5)] for p in geom]
            road_segments.append({"name": fixed_name, "dist": round(dist, 1), "pts": pts})
            for lat, lon in pts:
                if lat < min_lat:
                    min_lat = lat
                if lat > max_lat:
                    max_lat = lat
                if lon < min_lon:
                    min_lon = lon
                if lon > max_lon:
                    max_lon = lon

    bounds = [[round(min_lat, 5), round(min_lon, 5)], [round(max_lat, 5), round(max_lon, 5)]]
    hub_place = landmarks_by_name[HUB_NAME]
    hub_coords = [round(hub_place["lat"], 5), round(hub_place["lon"], 5)]
    hub_node = _resolve_nearest_node(hub_place, nodes)

    static_map_json = json.dumps(
        {"roads": road_segments, "places": map_places, "bounds": bounds, "hub": hub_coords},
        separators=(",", ":"),
    ).replace("</", "<\\/")

    return (
        nodes, raw_graph, road_graph, get_dist,
        customer_homes, navigable_landmarks, landmarks_hash, hub_coords, hub_node, static_map_json
    )


def _read_orders_disk():
    with open(ORDERS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data, False
    return data.get("orders", []), True


def get_orders_cached():
    if "orders_cache" not in st.session_state:
        st.session_state.orders_cache = _read_orders_disk()
    return st.session_state.orders_cache


def refresh_orders_cache():
    st.session_state.orders_cache = _read_orders_disk()


def rebuild_order_indexes(orders_list):
    order_st = BinarySearchST()
    ht = HashTable()
    for o in orders_list:
        oid = o["order_id"]
        order_st.put(oid, o)
        ht.put(oid, o)
    st.session_state.order_st = order_st
    st.session_state.order_hash = ht


def ensure_order_indexes():
    if "order_st" not in st.session_state or "order_hash" not in st.session_state:
        orders, _ = get_orders_cached()
        rebuild_order_indexes(orders)
    return st.session_state.order_st, st.session_state.order_hash


def index_put_order(order):
    order_st, ht = ensure_order_indexes()
    oid = order["order_id"]
    order_st.put(oid, order)
    ht.put(oid, order)


def index_delete_order(order_id, remaining_orders):
    order_st, ht = ensure_order_indexes()
    st_del = getattr(order_st, "delete", None) or getattr(order_st, "remove", None)
    ht_del = getattr(ht, "delete", None) or getattr(ht, "remove", None)
    if callable(st_del) and callable(ht_del):
        st_del(order_id)
        ht_del(order_id)
    else:
        rebuild_order_indexes(remaining_orders)


def _sync_batch_indexes(order_ids_set):
    ensure_order_indexes()
    orders, _ = get_orders_cached()
    for o in orders:
        if o["order_id"] in order_ids_set:
            index_put_order(o)


def write_orders_file(orders_list, wrapped=False):
    output = {"orders": orders_list} if wrapped else orders_list
    with open(ORDERS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    st.session_state.orders_cache = (orders_list, wrapped)


def update_order_status(order_id, new_status):
    orders, wrapped = get_orders_cached()
    updated = None
    for o in orders:
        if o["order_id"] == order_id:
            o["status"] = new_status
            updated = o
            break
    write_orders_file(orders, wrapped)
    if updated is not None:
        index_put_order(updated)


def delete_order(order_id):
    orders, wrapped = get_orders_cached()
    remaining = [o for o in orders if o["order_id"] != order_id]
    write_orders_file(remaining, wrapped)
    index_delete_order(order_id, remaining)


def reset_stale_in_progress_orders():
    orders, wrapped = _read_orders_disk()
    changed = False
    for o in orders:
        if (o.get("status") or "pending") == "in progress":
            o["status"] = "pending"
            changed = True
    if changed:
        write_orders_file(orders, wrapped)
    else:
        st.session_state.orders_cache = (orders, wrapped)
    rebuild_order_indexes(orders)


def toggle_theme():
    new_dark = not st.session_state.dark_mode
    st.session_state.dark_mode = new_dark
    st.query_params["theme"] = "dark" if new_dark else "light"
    st.rerun()


def theme_button(key, full_width=True):
    dark_now = st.session_state.dark_mode
    icon_label = ":material/light_mode:" if dark_now else ":material/dark_mode:"
    tip = "Switch to light mode" if dark_now else "Switch to night mode"
    if st.button(icon_label, key=key, help=tip, use_container_width=full_width):
        toggle_theme()


def render_mode_switcher():
    cur_mode = st.session_state.app_mode
    with st.container(key="mode_switch"):
        m1, m2 = st.columns([1, 1], gap="small")
        with m1:
            if st.button(
                "Delivery",
                type="primary" if cur_mode == "delivery" else "secondary",
                use_container_width=False,
                key="mode_btn_delivery",
            ):
                if cur_mode != "delivery":
                    st.session_state.app_mode = "delivery"
                    st.query_params["mode"] = "delivery"
                    st.rerun()
        with m2:
            if st.button(
                "Navigate",
                type="primary" if cur_mode == "navigate" else "secondary",
                use_container_width=False,
                key="mode_btn_navigate",
            ):
                if cur_mode != "navigate":
                    st.session_state.app_mode = "navigate"
                    st.query_params["mode"] = "navigate"
                    st.rerun()


def get_next_pending_batch(batch_size=5):
    batch, _ = load_next_pending_batch_from_file(ORDERS_PATH, OrderManager(), batch_size)
    return batch


def manager_for(order_ids):
    orders, wrapped = get_orders_cached()
    manager = OrderManager()
    for o in orders:
        if o["order_id"] in order_ids:
            manager.add_order(o)
    return manager, list(manager.big_orders_dict.values()), wrapped


def start_delivery_batch(order_ids):
    ids_set = set(order_ids)
    manager, batch, wrapped = manager_for(ids_set)
    manager.start_batch(batch)
    save_orders_file(ORDERS_PATH, manager, wrapped)
    refresh_orders_cache()
    _sync_batch_indexes(ids_set)


def complete_delivery_batch(order_ids):
    ids_set = set(order_ids)
    manager, batch, wrapped = manager_for(ids_set)
    while manager.deliver_next_order(batch):
        pass
    save_orders_file(ORDERS_PATH, manager, wrapped)
    refresh_orders_cache()
    _sync_batch_indexes(ids_set)


def build_full_trip_legs(nodes, raw_graph, route, plan, hub_coords):
    legs_payload = []
    legs = route.get("legs", [])
    stops = plan.get("route_stops", [])

    for idx, leg in enumerate(legs):
        road_coords = []
        path = leg.get("path", [])
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            geom = _find_segment_geometry(raw_graph, u, v)
            pts = geom if (geom and len(geom) >= 2) else ([nodes[u], nodes[v]] if u in nodes and v in nodes else [])
            for p in pts:
                pt = [round(p[0], 5), round(p[1], 5)]
                if not road_coords or road_coords[-1] != pt:
                    road_coords.append(pt)

        to_node = leg.get("to_node")
        inter_pt = [round(nodes[to_node][0], 5), round(nodes[to_node][1], 5)] if to_node in nodes else (road_coords[-1] if road_coords else None)
        if inter_pt and (not road_coords or road_coords[-1] != inter_pt):
            road_coords.append(inter_pt)

        stop = stops[idx] if idx < len(stops) else {}
        target = stop.get("target")
        is_return = (stop.get("order_id") is None)

        has_snap = False
        dest_pt = inter_pt
        dest_name = HUB_NAME if is_return else f"Intersection #{to_node}"

        if target and target.get("lat") is not None and target.get("lon") is not None:
            t_pt = [round(target["lat"], 5), round(target["lon"], 5)]
            dest_name = target.get("name", "Customer Home")
            if inter_pt and (abs(t_pt[0] - inter_pt[0]) > 1e-5 or abs(t_pt[1] - inter_pt[1]) > 1e-5):
                has_snap = True
                dest_pt = t_pt
        elif is_return and hub_coords and inter_pt:
            if abs(hub_coords[0] - inter_pt[0]) > 1e-5 or abs(hub_coords[1] - inter_pt[1]) > 1e-5:
                has_snap = True
                dest_pt = hub_coords

        dist_m = leg.get("cost", 0.0)
        legs_payload.append({
            "step": idx + 1,
            "order_id": stop.get("order_id"),
            "priority": stop.get("priority"),
            "name": dest_name,
            "to_node": to_node,
            "is_return": is_return,
            "dist_m": round(dist_m, 1),
            "eta_min": round((dist_m / SPEED_MPS) / 60.0, 1),
            "road_coords": road_coords,
            "inter_pt": inter_pt,
            "dest": dest_pt,
            "has_snap": has_snap,
        })
    return legs_payload


def plan_landmark_navigation(road_graph, nodes, raw_graph, from_item, to_item):
    start_node = from_item["nearest_node"]
    dest_node = to_item["nearest_node"]
    start_coords = [from_item["lat"], from_item["lon"]]
    start_stop = {
        "node_id": start_node,
        "node": start_node,
        "name": from_item["name"],
        "lat": start_coords[0],
        "lon": start_coords[1],
    }
    route_stops = [{
        "order_id": "NAV",
        "priority": 3,
        "node_id": dest_node,
        "node": dest_node,
        "target": {
            "name": to_item["name"],
            "lat": to_item["lat"],
            "lon": to_item["lon"],
        },
    }]
    route = route_delivery_stops(road_graph, start_stop, route_stops)
    total_dist = sum(leg.get("cost", 0.0) for leg in route.get("legs", []))
    total_time = total_dist / SPEED_MPS
    plan = {
        "start_stop": start_stop,
        "route_stops": route_stops,
        "total_distance": total_dist,
        "total_time": total_time,
        "origin": {
            "name": from_item["name"],
            "coords": start_coords,
            "node": start_node,
            "is_hub": (from_item["name"] == HUB_NAME),
        },
        "destination_name": to_item["name"],
    }
    legs_payload = build_full_trip_legs(nodes, raw_graph, route, plan, start_coords)
    return plan, route, legs_payload


MAP_TEMPLATE = r"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css" />
<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
<script src="https://unpkg.com/@maplibre/maplibre-gl-leaflet@0.0.22/leaflet-maplibre-gl.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; }
  html, body, #map { height:100%; width:100%; margin:0; padding:0; overflow:hidden; font-family:'Inter',-apple-system,'Segoe UI',sans-serif; }
  .leaflet-container { background:#e9eef2; font-family:inherit; }
  body.dark .leaflet-container { background:#0f131a; }
  .leaflet-control-attribution, .maplibregl-ctrl-attrib { display:none !important; }
  .card { position:absolute; z-index:1000; background:#fff; color:#111827; border-radius:18px; box-shadow:0 2px 6px rgba(0,0,0,.10),0 12px 32px rgba(0,0,0,.16); border:1px solid rgba(15,23,42,.06); }
  body.dark .card { background:#141923; color:#f1f5f9; border:1px solid rgba(255,255,255,.09); box-shadow:0 8px 30px rgba(0,0,0,.55); }
  .panel { left:14px; bottom:14px; width:clamp(268px,27vw,350px); max-height:calc(100% - 135px); display:none; flex-direction:column; overflow:hidden; }
  .panel-head { padding:12px 15px 9px; flex:none; }
  .head-row { display:flex; align-items:center; justify-content:space-between; gap:8px; }
  .veh-pill { display:inline-flex; align-items:center; gap:5px; padding:3px 9px; border-radius:999px; font-size:10.5px; font-weight:700; background:#f1f5f9; color:#334155; border:1px solid #e2e8f0; white-space:nowrap; flex:none; }
  .veh-pill svg { width:14px; height:14px; flex:none; }
  body.dark .veh-pill { background:#1e293b; color:#cbd5e1; border-color:#334155; }
  .eta { font-size:26px; font-weight:800; color:#188038; letter-spacing:-.03em; line-height:1.1; }
  body.dark .eta { color:#34d399; }
  .eta small { font-size:12.5px; font-weight:600; color:#5f6368; letter-spacing:0; margin-left:8px; }
  body.dark .eta small, body.dark .muted { color:#94a3b8; }
  .title { font-size:15.5px; font-weight:800; letter-spacing:-.02em; }
  .muted { font-size:11.5px; color:#6b7280; font-weight:500; margin-top:2px; }
  .progress { height:6px; border-radius:9px; background:#e8eaed; margin-top:9px; overflow:hidden; }
  body.dark .progress { background:#1e293b; }
  .progress i { display:block; height:100%; width:0; background:linear-gradient(90deg,#1a73e8,#34a853); }
  .ctrl-row { display:flex; gap:6px; padding:0 15px 9px; flex:none; }
  .ctrl-btn { flex:1; padding:7px 4px; border-radius:999px; border:1px solid #dadce0; background:#fff; color:#3c4043; font:700 11.5px 'Inter',sans-serif; cursor:pointer; }
  .ctrl-btn:hover { background:#f1f3f4; }
  .ctrl-btn.active { background:#111827; border-color:#111827; color:#fff; }
  body.dark .ctrl-btn { background:#1e2533; border-color:#2d3748; color:#e2e8f0; }
  body.dark .ctrl-btn.active { background:#3b82f6; border-color:#3b82f6; color:#fff; }
  .stop-list { overflow-y:auto; border-top:1px solid #eef0f3; padding:6px 8px; min-height:0; flex:1 1 auto; }
  body.dark .stop-list, body.dark .legend-row { border-color:#242c3c; }
  .stop-row { display:flex; align-items:center; gap:10px; padding:7px 8px; border-radius:12px; position:relative; }
  .stop-row + .stop-row::before { content:''; position:absolute; left:19px; top:-6px; height:12px; border-left:2px dotted #c4c9d0; }
  body.dark .stop-row + .stop-row::before { border-color:#334155; }
  .stop-row.active { background:#e8f0fe; }
  body.dark .stop-row.active { background:rgba(59,130,246,.18); }
  .stop-row .grow { flex:1; min-width:0; }
  .stop-row .name { font-size:12.5px; font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .s-badge { width:24px; height:24px; flex:none; border-radius:50%; background:#111827; color:#fff; font-size:11px; font-weight:800; display:flex; align-items:center; justify-content:center; }
  body.dark .s-badge { background:#334155; }
  .stop-row.active .s-badge { background:#1a73e8; }
  .stop-row.done .s-badge { background:#188038; }
  .stop-row.done .name { color:#6b7280; }
  .chip { font-size:10px; font-weight:800; padding:3px 7px; border-radius:999px; white-space:nowrap; }
  .p1 { background:#fce8e6; color:#c5221f; } .p2 { background:#fef0d6; color:#a35200; } .p3 { background:#e6f4ea; color:#137333; }
  .legend-row { display:flex; gap:12px; padding:7px 15px 9px; border-top:1px solid #eef0f3; font-size:10.5px; color:#6b7280; flex:none; }
  .legend-row i { display:inline-block; width:13px; height:4px; border-radius:4px; margin-right:4px; vertical-align:middle; }
  .nav-banner { left:14px; top:14px; width:clamp(268px,27vw,350px); display:none; overflow:hidden; background:#0b6e4f !important; color:#fff !important; border:none !important; }
  .nav-turn { display:flex; gap:12px; align-items:center; padding:11px 15px; }
  .nav-arrow { width:34px; height:34px; flex:none; transition:transform .2s; }
  .nav-dist { font-size:21px; font-weight:800; line-height:1.1; }
  .nav-street { font-size:12.5px; font-weight:600; opacity:.95; }
  .nav-ctx { background:rgba(0,0,0,.22); padding:6px 15px; font-size:11px; font-weight:600; }
  .tools { position:absolute; right:12px; top:12px; z-index:1000; display:flex; flex-direction:column; align-items:flex-end; gap:7px; }
  .seg { display:flex; padding:3px; border-radius:999px; background:#fff; box-shadow:0 3px 12px rgba(0,0,0,.18); }
  .seg button, .fab { border:0; background:transparent; color:#3c4043; font:700 11px 'Inter',sans-serif; padding:6px 12px; border-radius:999px; cursor:pointer; }
  .seg button.active { background:#111827; color:#fff; }
  .fab { background:#fff; box-shadow:0 3px 12px rgba(0,0,0,.18); }
  .fab.active { background:#1a73e8; color:#fff; }
  body.dark .seg, body.dark .fab { background:#141923; color:#e2e8f0; border:1px solid rgba(255,255,255,.1); }
  body.dark .seg button { color:#cbd5e1; }
  body.dark .seg button.active { background:#3b82f6; color:#fff; }
  .leaflet-bar { border:0 !important; box-shadow:0 3px 12px rgba(0,0,0,.2) !important; border-radius:12px !important; overflow:hidden; }
  body.dark .leaflet-bar a { background:#141923 !important; color:#f1f5f9 !important; border-bottom:1px solid #242c3c !important; }
  body.dark .leaflet-popup-content-wrapper, body.dark .leaflet-popup-tip { background:#141923; color:#f1f5f9; }
  .toast { position:absolute; top:18px; left:50%; transform:translate(-50%,-8px); z-index:1100; background:#111827; color:#fff; padding:9px 16px; border-radius:999px; font-size:12px; font-weight:700; box-shadow:0 8px 24px rgba(0,0,0,.3); opacity:0; transition:.25s; pointer-events:none; white-space:nowrap; }
  .toast.show { opacity:1; transform:translate(-50%,0); }
  .poi { width:100%; height:100%; border-radius:50%; border:2px solid #fff; display:flex; align-items:center; justify-content:center; box-shadow:0 2px 6px rgba(0,0,0,.34); transition:transform .15s ease; }
  .poi svg { display:block; margin:auto; }
  .poi:hover { transform:scale(1.18); }
  .hub-wrap { display:flex; flex-direction:row; align-items:center; gap:7px; width:max-content; }
  .hub-badge { width:34px; height:34px; flex:none; border-radius:50% 50% 50% 4px; transform:rotate(-45deg); background:#111827; border:2.5px solid #fff; display:flex; align-items:center; justify-content:center; box-shadow:0 4px 12px rgba(0,0,0,.38); }
  .hub-badge svg { transform:rotate(45deg); display:block; }
  .hub-label { margin:0; padding:5px 10px; border:1px solid rgba(17,24,39,.1); border-radius:9px; background:rgba(255,255,255,.96); color:#111827; font-size:11px; line-height:1.15; font-weight:800; white-space:nowrap; box-shadow:0 2px 8px rgba(0,0,0,.2); }
  body.dark .hub-label { background:rgba(20,25,35,.95); color:#f8fafc; border-color:rgba(255,255,255,.15); }
  .stop-pin { width:28px; height:28px; border-radius:50% 50% 50% 3px; transform:rotate(-45deg); background:#ea4335; border:2px solid #fff; color:#fff; display:flex; align-items:center; justify-content:center; box-shadow:0 3px 8px rgba(0,0,0,.35); }
  .stop-pin b { transform:rotate(45deg); font-size:11.5px; }
  .stop-pin.done { background:#188038; }
  .stop-pin.origin { background:#1a73e8; }
  .car-wrap { width:48px; height:48px; display:flex; align-items:center; justify-content:center; position:relative; }
  .car-wrap::before { content:''; position:absolute; inset:2px; border-radius:50%; background:rgba(26,115,232,.25); animation:pulse 1.6s ease-out infinite; }
  .car-wrap svg { position:relative; filter:drop-shadow(0 3px 5px rgba(0,0,0,.45)); }
  @keyframes pulse { from { transform:scale(.6); opacity:1; } to { transform:scale(1.6); opacity:0; } }
  @media (max-width:640px) {
    .leaflet-bottom.leaflet-right { bottom:8px !important; right:8px !important; }
    .leaflet-control-zoom { margin:0 !important; }
    .panel { left:8px; right:52px; bottom:8px; width:auto; max-height:36%; border-radius:14px; }
    .panel-head { padding:8px 11px; } .title { font-size:13px; } .muted { font-size:10.5px; } .eta { font-size:19px; }
    body.nav .panel { right:8px; } body.nav .leaflet-bottom.leaflet-right { bottom:40% !important; }
    .hub-label { font-size:9.5px; padding:3px 7px; } .legend-row { display:none; }
    .nav-banner { left:8px; right:8px; top:48px; width:auto; border-radius:14px; }
    .nav-turn { padding:8px 12px; } .nav-dist { font-size:17px; } .nav-arrow { width:28px; height:28px; }
    .tools { top:8px; right:8px; gap:5px; } .seg button, .fab { padding:5px 10px; font-size:10.5px; }
    .toast { top:54px; } body.nav .tools { top:140px; } body.nav .seg { position:fixed; top:8px; right:8px; } body.nav .toast { top:140px; }
  }
</style>
</head>
<body>
<div id="map"></div>
<div id="navBanner" class="card nav-banner">
  <div class="nav-turn">
    <svg id="navArrow" class="nav-arrow" viewBox="0 0 24 24" fill="#fff"><path d="M12 2l7 8h-4.5v12h-5V10H5z"/></svg>
    <div><div id="navDist" class="nav-dist"></div><div id="navStreet" class="nav-street"></div></div>
  </div>
  <div id="navCtx" class="nav-ctx"></div>
</div>
<div class="tools">
  <div class="seg">
    <button data-base="map" class="active">Map</button>
    <button data-base="sat">Satellite</button>
  </div>
  <button id="btnFollow" class="fab" style="display:none;">Follow car</button>
  <button id="btnOverview" class="fab">Overview</button>
</div>
<div id="toast" class="toast"></div>
<div id="panel" class="card panel"></div>
<script>
const STATIC = __STATIC__;
const { roads, places, hub } = STATIC;
const $ = id => document.getElementById(id);
const panel = $('panel');
const chip = p => `<span class="chip p${p}">${{1:'URGENT',2:'HIGH',3:'NORMAL'}[p] || 'P'+p}</span>`;
const fmtDist = m => m >= 1000 ? (m / 1000).toFixed(1) + ' km' : Math.max(0, Math.round(m / 10) * 10) + ' m';
let toastTimer = null;
function showToast(msg) {
  const t = $('toast'); t.textContent = msg; t.classList.add('show');
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2100);
}
function meters(a, b) { return L.latLng(a).distanceTo(L.latLng(b)); }
function bearingDeg(p1, p2) {
  const dy = p2[0] - p1[0], dx = (p2[1] - p1[1]) * Math.cos(p1[0] * Math.PI / 180);
  return (Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360;
}

const regionBounds = L.latLngBounds(STATIC.bounds);
let isMobile = window.innerWidth <= 640;
const map = L.map('map', {
  preferCanvas: true,
  zoomControl: false, attributionControl: false, zoomSnap: 0.25, maxZoom: 19,
  scrollWheelZoom: true, touchZoom: true, doubleClickZoom: true,
  maxBounds: regionBounds.pad(1.2), maxBoundsViscosity: 0.8
});
L.control.zoom({ position: 'bottomright' }).addTo(map);
map.fitBounds(regionBounds, {
  paddingTopLeft: isMobile ? [18, 52] : [360, 36],
  paddingBottomRight: isMobile ? [18, 90] : [60, 50]
});
map.setMinZoom(map.getZoom() - 1);

map.createPane('roadsPane'); map.getPane('roadsPane').style.zIndex = 410;
map.createPane('tripPane');  map.getPane('tripPane').style.zIndex = 450;
const roadCanvas = L.canvas({ pane: 'roadsPane', padding: 0.5 });

let resizeFrame = null;
window.addEventListener('resize', () => {
  if (resizeFrame) cancelAnimationFrame(resizeFrame);
  resizeFrame = requestAnimationFrame(() => {
    isMobile = window.innerWidth <= 640;
    map.invalidateSize({ animate: false, pan: false });
  });
});

const coordKey = p => p[0].toFixed(5) + ',' + p[1].toFixed(5);
const edgeName = {}, degree = {};
roads.forEach(r => {
  for (let i = 0; i < r.pts.length - 1; i++) {
    const a = coordKey(r.pts[i]), b = coordKey(r.pts[i + 1]);
    edgeName[a + '|' + b] = edgeName[b + '|' + a] = r.name;
    degree[a] = (degree[a] || 0) + 1; degree[b] = (degree[b] || 0) + 1;
  }
});
const nameOf = (a, b) => edgeName[coordKey(a) + '|' + coordKey(b)] || '';
function maneuversOf(pts) {
  const out = []; let along = 0;
  for (let i = 1; i < pts.length - 1; i++) {
    along += meters(pts[i - 1], pts[i]);
    const turn = ((bearingDeg(pts[i], pts[i + 1]) - bearingDeg(pts[i - 1], pts[i]) + 540) % 360) - 180;
    const junction = (degree[coordKey(pts[i])] || 0) >= 3;
    if (Math.abs(turn) > 60 || (junction && Math.abs(turn) > 35)) {
      out.push({ at: along, turn, street: nameOf(pts[i], pts[i + 1]) });
    }
  }
  return out;
}

let currentDark = false, currentBaseMode = 'map', base = null;
function vectorBase(style) {
  try { return L.maplibreGL({ style: 'https://tiles.openfreemap.org/styles/' + style }); }
  catch (e) { return L.layerGroup(); }
}
function setBase(name) {
  if (base) { try { map.removeLayer(base); } catch (e) {} base = null; }
  try {
    base = (name === 'sat')
      ? L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', { maxZoom: 19, maxNativeZoom: 18 }).addTo(map)
      : vectorBase(currentDark ? 'dark' : 'liberty').addTo(map);
  } catch (e) { base = null; }
}

const connectorLayer = L.layerGroup().addTo(map);
const casingLayer = L.layerGroup().addTo(map);
const fillLayer = L.layerGroup().addTo(map);
const laneLayer = L.layerGroup().addTo(map);
const roadLines = roads.map(r => {
  const main = r.name && (r.dist > 110 || r.name.includes('St') || r.name.includes('Axis'));
  const style = { renderer: roadCanvas, pane: 'roadsPane', lineCap: 'round', lineJoin: 'round' };
  const casing = L.polyline(r.pts, { ...style, weight: main ? 6.2 : 3.8, interactive: false }).addTo(casingLayer);
  const fill = L.polyline(r.pts, { ...style, weight: main ? 4.0 : 2.2 }).addTo(fillLayer);
  const lane = main ? L.polyline(r.pts, { ...style, weight: 0.9, dashArray: '5, 7', interactive: false }).addTo(laneLayer) : null;
  if (r.name) fill.bindTooltip(r.name, { sticky: true, direction: 'top' });
  return { casing, fill, lane, main };
});
const connectorLines = [];
places.forEach(p => {
  if (!p.nearest_pt) return;
  const isHub = p.kind === 'hub';
  const line = L.polyline([[p.lat, p.lon], p.nearest_pt], {
    renderer: roadCanvas, pane: 'roadsPane',
    weight: isHub ? 2.6 : 1.6, dashArray: isHub ? '5, 5' : '3, 4', opacity: isHub ? 0.9 : 0.65, interactive: false
  }).addTo(connectorLayer);
  const dot = L.circleMarker(p.nearest_pt, {
    renderer: roadCanvas, pane: 'roadsPane',
    radius: isHub ? 3.5 : 2.3, weight: 1.2, fillOpacity: 1, interactive: false
  }).addTo(connectorLayer);
  connectorLines.push({ line, dot, isHub });
});
const roadColors = {
  light: { casing: '#94a3b8', main: '#f8fafc', minor: '#ffffff', lane: '#cbd5e1', conn: '#64748b', hubConn: '#111827' },
  sat:   { casing: '#0f172a', main: '#334155', minor: '#475569', lane: '#facc15', conn: '#e2e8f0', hubConn: '#facc15' },
  dark:  { casing: '#070a10', main: '#2a3446', minor: '#1e2636', lane: '#475569', conn: '#64748b', hubConn: '#60a5fa' }
};
function paintRoads(mode) {
  const c = roadColors[mode];
  roadLines.forEach(r => {
    r.casing.setStyle({ color: c.casing, opacity: 0.9 });
    r.fill.setStyle({ color: r.main ? c.main : c.minor, opacity: 0.96 });
    if (r.lane) r.lane.setStyle({ color: c.lane, opacity: 0.7 });
  });
  connectorLines.forEach(cl => {
    const col = cl.isHub ? c.hubConn : c.conn;
    cl.line.setStyle({ color: col });
    cl.dot.setStyle({ color: col, fillColor: '#ffffff' });
  });
}
function loadSavedBase() {
  try { const v = window.parent.localStorage.getItem('city_nav_base_layer'); if (v === 'map' || v === 'sat') return v; } catch (e) {}
  try { const v = window.localStorage.getItem('city_nav_base_layer'); if (v === 'map' || v === 'sat') return v; } catch (e) {}
  try { const v = window.parent.__cityNavBaseLayer; if (v === 'map' || v === 'sat') return v; } catch (e) {}
  return 'map';
}
function saveBase(name) {
  try { window.parent.localStorage.setItem('city_nav_base_layer', name); } catch (e) {}
  try { window.localStorage.setItem('city_nav_base_layer', name); } catch (e) {}
  try { window.parent.__cityNavBaseLayer = name; } catch (e) {}
}
function applyBaseMode(name) {
  currentBaseMode = (name === 'sat') ? 'sat' : 'map';
  setBase(currentBaseMode);
  paintRoads(currentBaseMode === 'sat' ? 'sat' : (currentDark ? 'dark' : 'light'));
  document.querySelectorAll('[data-base]').forEach(b => b.classList.toggle('active', b.dataset.base === currentBaseMode));
}
document.querySelectorAll('[data-base]').forEach(btn => btn.onclick = () => {
  const name = btn.dataset.base;
  if (name === currentBaseMode) return;
  saveBase(name);
  applyBaseMode(name);
});

const icons = {
  home:        ['#475569', '<path d="M12 4L4 11h2.5v8h4v-5h3v5h4v-8H20L12 4z"/>', 24, 220],
  mosque:      ['#16a34a', '<path d="M12 2.5v2.5c3.6 1.3 5.5 3.6 5.5 6.5h-11c0-2.9 1.9-5.2 5.5-6.5zM5 12.5h14v8.5h-5v-4a2 2 0 00-4 0v4H5v-8.5z"/>', 28, 520],
  hospital:    ['#dc2626', '<path d="M19 3H5c-1.1 0-1.99.9-1.99 2L3 19c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-1 11h-4v4h-4v-4H6v-4h4V6h4v4h4v4z"/>', 28, 540],
  pharmacy:    ['#0d9488', '<path d="M21 5h-2.64l1.14-3.14L17.15 1l-1.46 4H3v2l2 6-2 6v2h18v-2l-2-6 2-6V5zm-5 9h-3v3h-2v-3H8v-2h3V9h2v3h3v2z"/>', 27, 510],
  school:      ['#4f46e5', '<path d="M5 13.18v4L12 21l7-3.82v-4L12 17l-7-3.82zM12 3L1 9l11 6 9-4.91V17h2V9L12 3z"/>', 27, 500],
  bank:        ['#1d4ed8', '<path d="M4 10v7h3v-7H4zm6 0v7h3v-7h-3zM2 22h19v-3H2v3zm14-12v7h3v-7h-3zm-4.5-9L2 6v2h19V6l-9.5-5z"/>', 27, 500],
  park:        ['#15803d', '<path d="M17 12h2L12 2 5.05 12H7l-3.9 6h6.92v4h3.96v-4H21z"/>', 27, 495],
  gas_station: ['#0284c7', '<path d="M19.77 7.23l.01-.01-3.72-3.72L15 4.56l2.11 2.11c-.94.36-1.61 1.26-1.61 2.33a2.5 2.5 0 002.5 2.5c.36 0 .69-.08 1-.21v7.21c0 .55-.45 1-1 1s-1-.45-1-1V14c0-1.1-.9-2-2-2h-1V5c0-1.1-.9-2-2-2H6c-1.1 0-2 .9-2 2v16h10v-7.5h1.5v5a2.5 2.5 0 005 0V9c0-.69-.28-1.32-.73-1.77zM12 10H6V5h6v5zm6 0c-.55 0-1-.45-1-1s.45-1 1-1 1 .45 1 1-.45 1-1 1z"/>', 27, 505],
  mall:        ['#2563eb', '<path d="M18 6h-2c0-2.21-1.79-4-4-4S8 3.79 8 6H6c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm-6-2c1.1 0 2 .9 2 2h-4c0-1.1.9-2 2-2zm0 10c-2.76 0-5-2.24-5-5h2c0 1.66 1.34 3 3 3s3-1.34 3-3h2c0 2.76-2.24 5-5 5z"/>', 28, 515],
  supermarket: ['#2563eb', '<path d="M7 18c-1.1 0-1.99.9-1.99 2S5.9 22 7 22s2-.9 2-2-.9-2-2-2zM1 2v2h2l3.6 7.59-1.35 2.45c-.16.28-.25.61-.25.96 0 1.1.9 2 2 2h12v-2H7.42c-.14 0-.25-.11-.25-.25l.03-.12.9-1.63h7.45c.75 0 1.41-.41 1.75-1.03l3.58-6.49A1.003 1.003 0 0020 4H5.21l-.94-2H1zm16 16c-1.1 0-1.99.9-1.99 2s.89 2 1.99 2 2-.9 2-2-.9-2-2-2z"/>', 27, 500],
  restaurant:  ['#ea580c', '<path d="M11 9H9V2H7v7H5V2H3v7c0 2.12 1.66 3.84 3.75 3.97V22h2.5v-9.03C11.34 12.84 13 11.12 13 9V2h-2v7zm5-3v8h2.5v8H21V2c-2.76 0-5 2.24-5 4z"/>', 27, 505],
  cafe:        ['#ea580c', '<path d="M20 3H4v10c0 2.21 1.79 4 4 4h6c2.21 0 4-1.79 4-4v-3h2c1.11 0 2-.89 2-2V5c0-1.11-.89-2-2-2zm0 5h-2V5h2v3zM4 19h16v2H4z"/>', 27, 495],
  club:        ['#0891b2', '<path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94.63 1.5 1.98 2.63 3.61 2.96V19H7v2h10v-2h-4v-3.1c1.63-.33 2.98-1.46 3.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2zM5 8V7h2v3.82C5.84 10.4 5 9.3 5 8zm14 0c0 1.3-.84 2.4-2 2.82V7h2v1z"/>', 27, 500],
  landmark:    ['#f59e0b', '<path d="M12 2.5l2.9 6.2 6.6.8-4.9 4.5 1.3 6.5L12 17.2 6.1 20.5l1.3-6.5-4.9-4.5 6.6-.8L12 2.5z"/>', 26, 480]
};
places.forEach(p => {
  let iconHtml, size, anchor, z;
  if (p.kind === 'hub') {
    iconHtml = '<div class="hub-wrap"><div class="hub-badge"><svg width="16" height="16" viewBox="0 0 24 24" fill="#fff"><path d="M7 2v8a2 2 0 01-1 1.7V22H4V11.7A2 2 0 013 10V2h1v6h1V2h1v6h1zm10 0c3 1 4 4 4 8v3h-3v9h-2V2z"/></svg></div><div class="hub-label">Gad Restaurant</div></div>';
    size = [155, 36]; anchor = [17, 18]; z = 750;
  } else {
    const [color, path, s, zi] = icons[p.kind] || icons.landmark;
    const svgS = Math.round(s * 0.58);
    iconHtml = `<div class="poi" style="background:${color}"><svg width="${svgS}" height="${svgS}" viewBox="0 0 24 24" fill="#fff">${path}</svg></div>`;
    size = [s, s]; anchor = [s / 2, s / 2]; z = zi;
  }
  const m = L.marker([p.lat, p.lon], { icon: L.divIcon({ className: '', html: iconHtml, iconSize: size, iconAnchor: anchor }), zIndexOffset: z }).addTo(map);
  const snapNote = p.nearest_pt ? `<br><small style="color:#6b7280">Snapped to Node #${p.nearest_node}</small>` : '';
  const info = `<b>${p.name}</b><br><span style="color:#6b7280">${p.type}</span>${snapNote}`;
  if (p.kind !== 'hub' && p.kind !== 'home') m.bindTooltip(info, { direction: 'top', offset: [0, -10] });
  m.bindPopup(info);
});

const tripLayer = L.layerGroup().addTo(map);
let overviewBounds = regionBounds;
const fitPadding = () => ({ paddingTopLeft: isMobile ? [20, 145] : [380, 60], paddingBottomRight: isMobile ? [20, window.innerHeight * 0.42] : [65, 60], maxZoom: 16.5 });
let follow = false;
function setFollow(on) { follow = on; $('btnFollow').classList.toggle('active', on); }
$('btnOverview').onclick = () => { setFollow(false); map.fitBounds(overviewBounds, fitPadding()); };
$('btnFollow').onclick = () => setFollow(!follow);
map.on('dragstart', () => setFollow(false));

let animTimer = null, initializedBase = false, lastTripSig = '', lastStage = '';

function applyState(STATE) {
  if (!STATE) return;
  const { stage, batch, legs, totalDist, totalMin, pending, initialDark, navMode, origin, vehicle } = STATE;
  const wantDark = !!initialDark;

  if (!initializedBase) {
    currentDark = wantDark;
    document.body.classList.toggle('dark', currentDark);
    applyBaseMode(loadSavedBase());
    initializedBase = true;
    setTimeout(() => map.invalidateSize({ animate: false, pan: false }), 80);
  } else if (wantDark !== currentDark) {
    currentDark = wantDark;
    document.body.classList.toggle('dark', currentDark);
    if (currentBaseMode === 'map') { setBase('map'); paintRoads(currentDark ? 'dark' : 'light'); }
  }

  const tripSig = JSON.stringify({ stage, batch, legs, totalDist, totalMin, pending, navMode, origin, vehicle });
  if (tripSig === lastTripSig) return;
  lastTripSig = tripSig;

  if (animTimer) { clearInterval(animTimer); animTimer = null; }
  tripLayer.clearLayers();
  document.body.classList.remove('nav');
  $('navBanner').style.display = 'none';
  $('btnFollow').style.display = 'none';
  setFollow(false);

  const isMoto = (vehicle === 'motorcycle');
  const vehLabel = isMoto ? 'Motorcycle' : 'Car';
  const vehBadgeIcon = isMoto
    ? '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M19.44 9.03L15.41 5H11v2h3.59l2 2H5c-2.8 0-5 2.2-5 5s2.2 5 5 5c2.46 0 4.45-1.69 4.9-4h1.65l2.77-2.77c-.21.54-.32 1.14-.32 1.77 0 2.8 2.2 5 5 5s5-2.2 5-5c0-2.65-1.97-4.77-4.56-4.97zM7.82 15C7.4 16.15 6.28 17 5 17c-1.63 0-3-1.37-3-3s1.37-3 3-3c1.28 0 2.4.85 2.82 2H5v2h2.82zM19 17c-1.66 0-3-1.34-3-3s1.34-3 3-3 3 1.34 3 3-1.34 3-3 3z"/></svg>'
    : '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M18.92 6.01C18.72 5.42 18.16 5 17.5 5h-11c-.66 0-1.21.42-1.42 1.01L3 12v8c0 .55.45 1 1 1h1c.55 0 1-.45 1-1v-1h12v1c0 .55.45 1 1 1h1c.55 0 1-.45 1-1v-8l-2.08-5.99zM6.5 16c-.83 0-1.5-.67-1.5-1.5S5.67 13 6.5 13s1.5.67 1.5 1.5S7.33 16 6.5 16zm11 0c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5zM5 11l1.5-4.5h11L19 11H5z"/></svg>';
  const vehBadge = `<span class="veh-pill">${vehBadgeIcon}${vehLabel}</span>`;

  if (stage === 'idle') {
    overviewBounds = regionBounds;
    panel.style.display = 'flex';
    panel.innerHTML = (navMode === 'landmark')
      ? `<div class="panel-head"><div class="title">City Navigator</div><div class="muted">Select a start and destination above to navigate</div></div>`
      : `<div class="panel-head"><div class="title">${pending ? 'Ready for deliveries' : 'Queue is empty'}</div><div class="muted">${pending} pending order(s) &bull; Hub: Gad Restaurant</div></div>`;
    if (lastStage && lastStage !== 'idle') {
      map.fitBounds(regionBounds, { paddingTopLeft: isMobile ? [18, 52] : [360, 36], paddingBottomRight: isMobile ? [18, 90] : [60, 50] });
    }
  }

  if (stage === 'batch_ready' && batch.length > 0) {
    panel.style.display = 'flex';
    panel.innerHTML = `<div class="panel-head"><div class="head-row"><div class="title">${batch.length} order${batch.length > 1 ? 's' : ''} ready</div>${vehBadge}</div><div class="muted">Press Start Delivery to optimize the route</div></div><div class="stop-list">${batch.map((o, i) => `<div class="stop-row"><div class="s-badge">${i + 1}</div><div class="grow"><div class="name">${o.name}</div><div class="muted">Order #${o.order_id}</div></div>${chip(o.priority)}</div>`).join('')}</div>`;
    const homes = places.filter(p => batch.some(o => o.name === p.name)).map(p => [p.lat, p.lon]);
    homes.forEach(pt => L.circleMarker(pt, { pane: 'tripPane', radius: 16, color: '#1a73e8', weight: 2.5, fillOpacity: 0.14 }).addTo(tripLayer));
    if (homes.length) { overviewBounds = L.latLngBounds(homes.concat([hub])); map.fitBounds(overviewBounds, fitPadding()); }
  }

  if (stage === 'delivering' && legs.length > 0) {
    const isLandmarkNav = (navMode === 'landmark');
    const tripOrigin = (isLandmarkNav && origin && origin.coords) ? origin.coords : hub;
    const tripOriginName = (isLandmarkNav && origin && origin.name) ? origin.name : 'Gad Restaurant';
    const orderLegs = isLandmarkNav ? legs : legs.filter(l => !l.is_return);
    document.body.classList.add('nav');
    $('navBanner').style.display = 'block';
    panel.style.display = 'flex';
    $('btnFollow').style.display = 'block';
    $('btnFollow').textContent = isMoto ? 'Follow bike' : 'Follow car';
    const originLine = isLandmarkNav ? `<div class="muted" style="margin-top:2px;">From: ${tripOriginName}</div>` : '';
    panel.innerHTML = `<div class="panel-head"><div class="head-row"><div class="eta"><span id="etaMin">${totalMin}</span> min<small id="etaDist">${fmtDist(totalDist)} left</small></div>${vehBadge}</div><div class="muted" id="etaArrive"></div>${originLine}<div class="progress"><i id="bar"></i></div></div><div class="ctrl-row"><button id="btnPause" class="ctrl-btn">Pause</button><button id="spd1" class="ctrl-btn active">1x</button><button id="spd2" class="ctrl-btn">2x</button><button id="spd3" class="ctrl-btn">3x</button></div><div class="stop-list">${orderLegs.map((l, i) => `<div id="row-${i}" class="stop-row"><div id="badge-${i}" class="s-badge">${isLandmarkNav ? 'B' : (i + 1)}</div><div class="grow"><div class="name">${l.name}</div><div class="muted">${isLandmarkNav ? 'Destination' : '#' + l.order_id} • <span id="stat-${i}">${fmtDist(l.dist_m)} • ${l.eta_min} min</span>${l.has_snap ? ' • Snap' : ''}</div></div>${isLandmarkNav ? '<span class="chip p3">NAV</span>' : chip(l.priority)}</div>`).join('')}</div><div class="legend-row"><span><i style="background:#1a73e8"></i>Route</span><span><i style="background:#f29900"></i>Snap</span><span><i style="background:#9aa0a6"></i>Driven</span></div>`;
    const arrive = new Date(Date.now() + totalMin * 60000);
    $('etaArrive').textContent = 'Trip ends about ' + arrive.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    const allPts = [tripOrigin];
    legs.forEach(leg => {
      leg.road_coords.forEach(pt => allPts.push(pt));
      if (leg.dest) allPts.push(leg.dest);
      if (leg.road_coords.length >= 2) L.polyline(leg.road_coords, { pane: 'tripPane', color: (!isLandmarkNav && leg.is_return) ? '#5f6368' : '#1a73e8', weight: 5, opacity: 0.75, dashArray: (!isLandmarkNav && leg.is_return) ? '2, 9' : null, interactive: false }).addTo(tripLayer);
    });
    overviewBounds = L.latLngBounds(allPts);
    map.fitBounds(overviewBounds, fitPadding());

    const casing = L.polyline([], { pane: 'tripPane', color: '#fff', weight: 10, opacity: 0.95, interactive: false }).addTo(tripLayer);
    const active = L.polyline([], { pane: 'tripPane', color: '#1a73e8', weight: 6.5, opacity: 1, interactive: false }).addTo(tripLayer);
    const driven = L.polyline([], { pane: 'tripPane', color: '#9aa0a6', weight: 4.5, opacity: 1, interactive: false }).addTo(tripLayer);
    const firstRoadPt = legs[0].road_coords[0] || tripOrigin;
    const originHasSnap = (Math.abs(tripOrigin[0] - firstRoadPt[0]) > 1e-5 || Math.abs(tripOrigin[1] - firstRoadPt[1]) > 1e-5);
    if (originHasSnap) {
      L.polyline([tripOrigin, firstRoadPt], { pane: 'tripPane', color: '#f29900', weight: 3, dashArray: '3, 6' }).addTo(tripLayer);
      L.circleMarker(firstRoadPt, { pane: 'tripPane', radius: 4.5, color: '#f29900', weight: 2.5, fillColor: '#fff', fillOpacity: 1 }).addTo(tripLayer).bindTooltip(`${tripOriginName} Nearest Node`, { direction: 'top' });
    }
    if (isLandmarkNav && origin && !origin.is_hub) {
      const startIcon = L.divIcon({ className: '', html: '<div class="stop-pin origin"><b>A</b></div>', iconSize: [28, 28], iconAnchor: [14, 34] });
      L.marker(tripOrigin, { icon: startIcon, zIndexOffset: 650 }).addTo(tripLayer).bindPopup(`<b>Start</b><br>${tripOriginName}`);
    }
    let n = 0;
    legs.forEach((leg, i) => {
      if ((!isLandmarkNav && leg.is_return) || !leg.dest) return;
      n++;
      if (leg.has_snap && leg.inter_pt) {
        L.polyline([leg.inter_pt, leg.dest], { pane: 'tripPane', color: '#f29900', weight: 3, dashArray: '3, 6' }).addTo(tripLayer);
        L.circleMarker(leg.inter_pt, { pane: 'tripPane', radius: 4.5, color: '#f29900', weight: 2.5, fillColor: '#fff', fillOpacity: 1 }).addTo(tripLayer).bindTooltip(`Nearest Intersection (#${leg.to_node})`, { direction: 'top' });
      }
      const pinLabel = isLandmarkNav ? 'B' : n;
      const icon = L.divIcon({ className: '', html: `<div id="pin-${i}" class="stop-pin"><b>${pinLabel}</b></div>`, iconSize: [28, 28], iconAnchor: [14, 34] });
      const snapTxt = leg.has_snap ? `Nearest Intersection #${leg.to_node} → Destination` : `At Intersection #${leg.to_node}`;
      L.marker(leg.dest, { icon, zIndexOffset: 650 }).addTo(tripLayer).bindPopup(`<b>${isLandmarkNav ? 'Destination' : 'Stop #' + n}</b><br>${leg.name}<br><small>${snapTxt}</small>`);
    });
    const carSvg = isMoto
      ? `<div class="car-wrap"><svg class="car-rot" width="34" height="44" viewBox="0 0 40 52"><path d="M16 11 L11 1 L29 1 L24 11 Z" fill="rgba(253,224,71,0.38)"/><rect x="17.5" y="3" width="5" height="10" rx="2.5" fill="#111827" stroke="#ffffff" stroke-width="1.5"/><rect x="17.5" y="39" width="5" height="10" rx="2.5" fill="#111827" stroke="#ffffff" stroke-width="1.5"/><ellipse cx="9.5" cy="11.8" rx="2.6" ry="1.3" transform="rotate(-22 9.5 11.8)" fill="#e2e8f0" stroke="#0f172a" stroke-width="1"/><ellipse cx="30.5" cy="11.8" rx="2.6" ry="1.3" transform="rotate(22 30.5 11.8)" fill="#e2e8f0" stroke="#0f172a" stroke-width="1"/><path d="M5.5 18.2 C11 12.2, 29 12.2, 34.5 18.2" fill="none" stroke="#ffffff" stroke-width="6.6" stroke-linecap="round"/><path d="M5.5 18.2 C11 12.2, 29 12.2, 34.5 18.2" fill="none" stroke="#0f172a" stroke-width="3.6" stroke-linecap="round"/><path d="M15 12.5 Q20 9.5 25 12.5 L24 38 Q20 40.5 16 38 Z" fill="#111827" stroke="#ffffff" stroke-width="1.4"/><ellipse cx="20" cy="10.2" rx="2.8" ry="1.6" fill="#fde047"/><rect x="12.5" y="31.5" width="15" height="12" rx="2.8" fill="#f97316" stroke="#ffffff" stroke-width="1.6"/><line x1="15.2" y1="35.5" x2="24.8" y2="35.5" stroke="#ffedd5" stroke-width="1.4" stroke-linecap="round"/><path d="M13 25 L8.5 18" fill="none" stroke="#1e293b" stroke-width="3.8" stroke-linecap="round"/><path d="M27 25 L31.5 18" fill="none" stroke="#1e293b" stroke-width="3.8" stroke-linecap="round"/><ellipse cx="20" cy="25.5" rx="8.6" ry="4.8" fill="#1e293b" stroke="#ffffff" stroke-width="1.4"/><circle cx="20" cy="22.8" r="5.6" fill="#2563eb" stroke="#ffffff" stroke-width="1.7"/><path d="M15.6 20.4 Q20 17.2 24.4 20.4 Q20 21.8 15.6 20.4 Z" fill="#0f172a"/><path d="M17.5 25.4 Q20 26.8 22.5 25.4" fill="none" stroke="#93c5fd" stroke-width="1.2" stroke-linecap="round"/></svg></div>`
      : `<div class="car-wrap"><svg class="car-rot" width="22" height="34" viewBox="0 0 26 40"><rect x="3" y="2" width="20" height="36" rx="8" fill="#111827" stroke="#fff" stroke-width="2"/><path d="M6.5 13q6.5-4 13 0l-1.5 5h-10z" fill="#8ab4f8"/><rect x="7.5" y="28" width="11" height="4" rx="1.5" fill="#8ab4f8"/><circle cx="8" cy="5.5" r="1.6" fill="#fde293"/><circle cx="18" cy="5.5" r="1.6" fill="#fde293"/></svg></div>`;
    const car = L.marker(originHasSnap ? tripOrigin : firstRoadPt, { icon: L.divIcon({ className: '', html: carSvg, iconSize: [48, 48], iconAnchor: [24, 24] }), zIndexOffset: 1000 }).addTo(tripLayer);

    const timeline = [];
    let roadTotal = 0, legAlong = 0;
    function pushSegment(p1, p2, legIdx, phase, arrivedLast) {
      const dist = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
      const steps = Math.max(2, Math.min(20, Math.ceil(dist / 0.00008)));
      const angle = bearingDeg(p1, p2);
      const len = phase === 'road' ? meters(p1, p2) : 0;
      const legBefore = phase === 'road' ? legAlong : 0;
      for (let s = 0; s <= steps; s++) {
        const t = s / steps;
        timeline.push({ latlng: [p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])], angle, legIdx, phase, along: legBefore + t * len, total: roadTotal + t * len, arrived: s === steps && arrivedLast });
      }
      roadTotal += len; legAlong += len;
    }
    if (originHasSnap) pushSegment(tripOrigin, firstRoadPt, 0, 'hub_out', false);
    legs.forEach((leg, legIdx) => {
      const pts = leg.road_coords; legAlong = 0; leg.maneuvers = maneuversOf(pts);
      const isFinalStop = isLandmarkNav || !leg.is_return;
      for (let i = 0; i < pts.length - 1; i++) pushSegment(pts[i], pts[i + 1], legIdx, 'road', i === pts.length - 2 && !leg.has_snap && isFinalStop);
      leg.len = legAlong;
      if (leg.has_snap && leg.inter_pt && leg.dest) {
        pushSegment(leg.inter_pt, leg.dest, legIdx, 'snap_in', isFinalStop);
        if (legIdx < legs.length - 1) pushSegment(leg.dest, leg.inter_pt, legIdx, 'snap_out', false);
      } else if (pts.length === 1) pushSegment(pts[0], pts[0], legIdx, 'road', isFinalStop);
    });

    let activeLeg = -1, activePhase = '', frameIdx = 0, pauseTicks = 0, isPaused = false, speed = 1;
    $('btnPause').onclick = () => { isPaused = !isPaused; $('btnPause').textContent = isPaused ? 'Resume' : 'Pause'; };
    [1, 2, 3].forEach(v => $('spd' + v).onclick = () => { speed = v; [1, 2, 3].forEach(x => $('spd' + x).classList.toggle('active', x === v)); startLoop(); });
    function setBanner(dist, street, turn, ctx) { $('navDist').textContent = dist; $('navStreet').textContent = street; $('navCtx').textContent = ctx; $('navArrow').style.transform = `rotate(${turn}deg)`; }
    const roadTotalAll = roadTotal;

    function tick() {
      if (isPaused) return;
      if (pauseTicks > 0) { pauseTicks--; return; }
      if (frameIdx >= timeline.length) {
        clearInterval(animTimer); animTimer = null;
        if (isLandmarkNav) { setBanner('Arrived', legs[0].name, 0, 'Destination reached'); showToast(`Arrived at ${legs[0].name}`); }
        else { setBanner('Trip complete', 'Returned to Gad Restaurant', 0, `All ${orderLegs.length} orders delivered`); showToast('Back at Gad Restaurant — Ready for next batch'); }
        $('etaMin').textContent = '0'; $('etaDist').textContent = 'arrived'; $('bar').style.width = '100%';
        return;
      }
      const f = timeline[frameIdx], leg = legs[f.legIdx];
      if (f.legIdx !== activeLeg || f.phase !== activePhase) {
        if (f.legIdx !== activeLeg) { casing.setLatLngs(leg.road_coords); active.setLatLngs(leg.road_coords); active.setStyle({ color: (!isLandmarkNav && leg.is_return) ? '#5f6368' : '#1a73e8' }); }
        activeLeg = f.legIdx; activePhase = f.phase;
        if (isLandmarkNav || !leg.is_return) { const row = $('row-' + activeLeg); if (row && !row.classList.contains('done')) { row.classList.add('active'); $('stat-' + activeLeg).textContent = 'In progress'; row.scrollIntoView({ block: 'nearest' }); } }
      }
      const ctx = isLandmarkNav ? `${tripOriginName} → ${leg.name}` : (leg.is_return ? 'Returning to hub' : `Stop ${f.legIdx + 1} of ${orderLegs.length} • Order #${leg.order_id}`);
      if (f.phase === 'hub_out') setBanner('Departing', `${tripOriginName} → Road Network`, 0, ctx);
      else if (f.phase === 'snap_in') setBanner('Last mile', 'Nearest Node → ' + leg.name, 0, ctx);
      else if (f.phase === 'snap_out') setBanner('Head back', 'Returning to the road network', 180, ctx);
      else {
        const next = leg.maneuvers.find(m => m.at > f.along + 1);
        if (next) { const side = next.turn > 0 ? 'right' : 'left'; const verb = Math.abs(next.turn) > 150 ? 'Make a U-turn' : 'Turn ' + side; setBanner(fmtDist(next.at - f.along), verb + (next.street ? ' onto ' + next.street : ''), Math.max(-135, Math.min(135, next.turn)), ctx); }
        else setBanner(fmtDist(leg.len - f.along), 'Continue to ' + leg.name, 0, ctx);
      }
      car.setLatLng(f.latlng);
      const carEl = car.getElement(); const rot = carEl ? carEl.querySelector('.car-rot') : null;
      if (rot) rot.style.transform = `rotate(${f.angle}deg)`;
      if (follow) map.setView(f.latlng, Math.max(map.getZoom(), 17), { animate: false });
      if (f.phase === 'road') {
        if (!driven.ring || driven.legIdx !== f.legIdx) { driven.ring = []; driven.legIdx = f.legIdx; (driven.rings = driven.rings || []).push(driven.ring); }
        driven.ring.push(f.latlng); driven.setLatLngs(driven.rings);
        const frac = roadTotalAll ? f.total / roadTotalAll : 1;
        $('bar').style.width = (frac * 100).toFixed(1) + '%'; $('etaDist').textContent = fmtDist(totalDist * (1 - frac)) + ' left'; $('etaMin').textContent = (totalMin * (1 - frac)).toFixed(1);
      }
      if (f.arrived && (isLandmarkNav || !leg.is_return)) {
        const pin = $('pin-' + f.legIdx); if (pin) { pin.classList.add('done'); pin.innerHTML = '<b>&#10003;</b>'; }
        const row = $('row-' + f.legIdx); if (row) { row.classList.remove('active'); row.classList.add('done'); $('badge-' + f.legIdx).innerHTML = '&#10003;'; $('stat-' + f.legIdx).textContent = 'Arrived'; }
        showToast(isLandmarkNav ? `Arrived at ${leg.name}` : `Order #${leg.order_id} delivered`); pauseTicks = 20;
      }
      frameIdx++;
    }
    function startLoop() { if (animTimer) clearInterval(animTimer); animTimer = setInterval(tick, Math.max(10, Math.round(30 / speed))); }
    startLoop();
  }
  lastStage = stage;
}

applyBaseMode(loadSavedBase());
initializedBase = true;
setTimeout(() => map.invalidateSize({ animate: false, pan: false }), 120);

try {
  window.parent.__cityNavSetState = applyState;
  if (window.parent.__cityNavLatestState) {
    applyState(window.parent.__cityNavLatestState);
  }
} catch (e) {}
(function installDropdownHScroll() {
  try {
    const pWin = window.parent;
    const pDoc = pWin.document;
    if (!pDoc || !pDoc.body || pWin.__cityNavDropdownReady) return;
    pWin.__cityNavDropdownReady = true;

    const ctx2d = pDoc.createElement('canvas').getContext('2d');
    ctx2d.font = "500 13.5px Inter, -apple-system, BlinkMacSystemFont, sans-serif";

    function fixPopover(pop) {
      const options = pop.querySelectorAll('[role="option"], li');
      if (!options.length) return;
      const scroller =
        pop.querySelector('[data-testid="stSelectboxVirtualDropdown"]') ||
        pop.querySelector('ul[role="listbox"]') ||
        pop.querySelector('[data-baseweb="menu"]');
      if (!scroller) return;

      const viewW = scroller.clientWidth || 0;
      let maxW = Math.max(viewW, parseFloat(scroller.dataset.maxOptW || '0') || 0);

      options.forEach(opt => {
        const txt = (opt.textContent || '').trim();
        if (!txt) return;
        const needed = Math.ceil(ctx2d.measureText(txt).width + 38);
        if (needed > maxW) maxW = needed;
      });

      if (maxW <= viewW + 2) return;
      scroller.dataset.maxOptW = String(maxW);
      scroller.style.setProperty('overflow-x', 'auto', 'important');
      scroller.style.setProperty('overflow-y', 'auto', 'important');
      scroller.style.setProperty('-webkit-overflow-scrolling', 'touch');
      scroller.style.setProperty('touch-action', 'pan-x pan-y', 'important');

      const innerSpacer = (scroller.firstElementChild && !scroller.firstElementChild.matches('[role="option"], li'))
        ? scroller.firstElementChild : null;
      if (innerSpacer) {
        innerSpacer.style.setProperty('width', maxW + 'px', 'important');
        innerSpacer.style.setProperty('min-width', '100%', 'important');
        innerSpacer.style.setProperty('overflow', 'visible', 'important');
      }

      options.forEach(opt => {
        if (opt.dataset.hSized === String(maxW)) return;
        opt.dataset.hSized = String(maxW);
        opt.style.setProperty('white-space', 'nowrap', 'important');
        opt.style.setProperty('overflow', 'visible', 'important');
        opt.style.setProperty('text-overflow', 'clip', 'important');
        opt.style.setProperty('max-width', 'none', 'important');
        opt.style.setProperty('width', maxW + 'px', 'important');
        opt.style.setProperty('min-width', '100%', 'important');
        opt.querySelectorAll('div, span').forEach(ch => {
          ch.style.setProperty('white-space', 'nowrap', 'important');
          ch.style.setProperty('overflow', 'visible', 'important');
          ch.style.setProperty('text-overflow', 'clip', 'important');
          ch.style.setProperty('max-width', 'none', 'important');
        });
      });

      if (!scroller.dataset.hScrollBound) {
        scroller.dataset.hScrollBound = '1';
        let stTimer = null;
        scroller.addEventListener('scroll', () => {
          if (stTimer) return;
          stTimer = setTimeout(() => { stTimer = null; fixPopover(pop); }, 60);
        }, { passive: true });
      }
    }

    let scanTimer = null;
    function schedulePopoverScan() {
      if (scanTimer) return;
      scanTimer = setTimeout(() => {
        scanTimer = null;
        const pops = pDoc.querySelectorAll('div[data-baseweb="popover"]');
        if (pops.length) pops.forEach(fixPopover);
      }, 40);
    }

    const obs = new pWin.MutationObserver((mutations) => {
      for (let i = 0; i < mutations.length; i++) {
        const nodes = mutations[i].addedNodes;
        for (let j = 0; j < nodes.length; j++) {
          const n = nodes[j];
          if (n.nodeType !== 1) continue;
          if (
            (n.matches && (n.matches('div[data-baseweb="popover"]') || n.matches('[role="option"], li'))) ||
            (n.querySelector && n.querySelector('div[data-baseweb="popover"], [data-testid="stSelectboxVirtualDropdown"]'))
          ) {
            schedulePopoverScan();
            return;
          }
        }
      }
    });
    obs.observe(pDoc.body, { childList: true, subtree: true });
    pWin.__cityNavDropdownObs = obs;
  } catch (e) {}
})();
</script>
</body>
</html>
"""


@st.cache_resource
def get_static_map_html(static_map_json):
    return MAP_TEMPLATE.replace("__STATIC__", static_map_json)


def render_navigation_map(
    static_map_json, stage, batch, plan, legs_payload, pending_count, dark_mode,
    nav_mode="delivery", vehicle="car"
):
    components.html(get_static_map_html(static_map_json), height=600, scrolling=False)

    state_payload = {
        "stage": stage,
        "batch": [{"order_id": o["order_id"], "priority": o["priority"], "name": o["name"]} for o in (batch or [])],
        "legs": legs_payload or [],
        "totalDist": round(plan["total_distance"], 0) if plan else 0,
        "totalMin": round(plan["total_time"] / 60.0, 1) if plan else 0,
        "pending": pending_count,
        "initialDark": dark_mode,
        "navMode": nav_mode,
        "origin": plan.get("origin") if plan else None,
        "vehicle": vehicle,
    }
    state_json = json.dumps(state_payload, separators=(",", ":")).replace("</", "<\\/")
    bridge_html = (
        f"<script>(function(){{var s={state_json};"
        f"try{{window.parent.__cityNavLatestState=s;"
        f"if(typeof window.parent.__cityNavSetState==='function')window.parent.__cityNavSetState(s);}}"
        f"catch(e){{}}}})();</script>"
    )
    components.html(bridge_html, height=0, scrolling=False)


@st.dialog("New Delivery Order", width="small")
def add_order_dialog(customer_homes):
    components.html(
        """<script>
        (function() {
          const doc = window.parent.document;
          const applyBlack = () => {
            doc.querySelectorAll('[data-testid="stDialog"] h2, [role="dialog"] h2, [data-testid="stDialog"] [data-testid="stWidgetLabel"], [data-testid="stDialog"] [data-testid="stWidgetLabel"] *').forEach(el => {
              el.style.setProperty('color', '#111827', 'important');
              el.style.setProperty('-webkit-text-fill-color', '#111827', 'important');
            });
          };
          applyBlack();
          setTimeout(applyBlack, 50);
          setTimeout(applyBlack, 200);
        })();
        </script>""",
        height=0,
        scrolling=False,
    )
    selected_home = st.selectbox("Customer Home Address", customer_homes)
    priority_map = {"Priority 1 — Urgent": 1, "Priority 2 — High": 2, "Priority 3 — Normal": 3}
    selected_prio = st.selectbox("Priority Level", list(priority_map.keys()))

    if st.button("Confirm Order", type="primary", use_container_width=True):
        orders, wrapped = get_orders_cached()
        next_id = max([o["order_id"] for o in orders], default=100) + 1
        manager = OrderManager()
        manager.add_order({"order_id": next_id, "name": selected_home, "priority": priority_map[selected_prio]})
        new_order = manager.big_orders_dict[next_id]
        write_orders_file(orders + [new_order], wrapped)
        index_put_order(new_order)
        st.session_state.pending_toast = f"Order #{next_id} added to queue."
        st.rerun(scope="app")


@st.fragment
def add_order_trigger(customer_homes, label="+ Add", key=None, full_width=True):
    if st.button(label, key=key, use_container_width=full_width):
        add_order_dialog(customer_homes)


def _on_delivery_vehicle_change():
    v = st.session_state.delivery_vehicle_picker
    st.session_state.delivery_vehicle = v
    st.query_params["dveh"] = v
    limit = VEHICLE_LIMITS[v]
    if st.session_state.get("delivery_batch_size", 5) > limit:
        st.session_state.delivery_batch_size = limit
        st.query_params["bsize"] = str(limit)
    if "dynamic_batch_size" in st.session_state and st.session_state.dynamic_batch_size > limit:
        st.session_state.dynamic_batch_size = limit


def _on_batch_size_change():
    sz = st.session_state.dynamic_batch_size
    st.session_state.delivery_batch_size = sz
    st.query_params["bsize"] = str(sz)


def _on_nav_vehicle_change():
    v = st.session_state.nav_vehicle_picker
    st.session_state.nav_vehicle = v
    st.query_params["nveh"] = v


def _on_nav_from_change():
    st.session_state.nav_from = st.session_state.landmark_from_val


def _on_nav_to_change():
    st.session_state.nav_to = st.session_state.landmark_to_val


@st.fragment
def dispatch_controls(nodes, raw_graph, road_graph, get_dist, hub_coords, pending_count):
    stage = st.session_state.stage
    with st.container(key="dispatch_wrap"):
        if stage == "idle":
            if pending_count == 0:
                st.button(
                    "No Pending Orders",
                    type="primary",
                    key="btn_no_pending",
                    use_container_width=True,
                    disabled=True,
                )
            else:
                if "delivery_vehicle_picker" not in st.session_state:
                    st.session_state.delivery_vehicle_picker = st.session_state.delivery_vehicle

                b_veh, b_sz, b_rec = st.columns([1.35, 0.72, 1.25], gap="small", vertical_alignment="center")
                with b_veh:
                    vehicle = st.selectbox(
                        "Delivery Vehicle",
                        options=["car", "motorcycle"],
                        format_func=lambda v: f"{VEHICLE_LABELS[v]} (max {VEHICLE_LIMITS[v]})",
                        label_visibility="collapsed",
                        key="delivery_vehicle_picker",
                        on_change=_on_delivery_vehicle_change,
                    )
                    st.session_state.delivery_vehicle = vehicle

                max_batch = min(VEHICLE_LIMITS[vehicle], pending_count)
                saved_bs = min(max(1, int(st.session_state.delivery_batch_size)), max_batch)
                st.session_state.delivery_batch_size = saved_bs
                if (
                    "dynamic_batch_size" not in st.session_state
                    or st.session_state.dynamic_batch_size > max_batch
                    or st.session_state.dynamic_batch_size < 1
                ):
                    st.session_state.dynamic_batch_size = saved_bs

                with b_sz:
                    batch_size = st.selectbox(
                        "Batch Size",
                        options=list(range(1, max_batch + 1)),
                        format_func=lambda x: f"{x}x",
                        label_visibility="collapsed",
                        key="dynamic_batch_size",
                        on_change=_on_batch_size_change,
                    )
                with b_rec:
                    label_txt = f"Receive {batch_size} Order" + ("s" if batch_size > 1 else "")
                    if st.button(label_txt, type="primary", key="btn_receive_batch", use_container_width=True):
                        batch = get_next_pending_batch(batch_size)
                        if batch:
                            st.session_state.batch = batch
                            st.session_state.stage = "batch_ready"
                            st.rerun(scope="app")
        elif stage == "batch_ready":
            b_go, b_rel = st.columns([1.4, 1], gap="small", vertical_alignment="center")
            with b_go:
                if st.button("Start Delivery", type="primary", key="btn_start_delivery", use_container_width=True):
                    with st.spinner("Optimizing (MST + LP + Dijkstra)..."):
                        plan = plan_delivery_order(
                            st.session_state.batch, get_dist,
                            landmarks_path=str(LANDMARKS_PATH),
                            speed_mps=SPEED_MPS, return_to_start=True,
                        )
                        route = route_delivery_stops(road_graph, plan["start_stop"], plan["route_stops"])
                        legs_payload = build_full_trip_legs(nodes, raw_graph, route, plan, hub_coords)
                    start_delivery_batch([o["order_id"] for o in st.session_state.batch])
                    st.session_state.plan = plan
                    st.session_state.route = route
                    st.session_state.legs_payload = legs_payload
                    st.session_state.stage = "delivering"
                    st.rerun(scope="app")
            with b_rel:
                if st.button("Release", key="btn_release_batch", use_container_width=True):
                    st.session_state.batch = []
                    st.session_state.stage = "idle"
                    st.rerun(scope="app")
        elif stage == "delivering":
            if st.button(
                "Complete Trip & Next Batch",
                type="primary",
                key="btn_complete_trip",
                use_container_width=True,
            ):
                complete_delivery_batch([o["order_id"] for o in st.session_state.batch])
                st.session_state.batch = []
                st.session_state.plan = None
                st.session_state.route = None
                st.session_state.legs_payload = None
                st.session_state.stage = "idle"
                st.session_state.pending_toast = "Batch marked as Delivered."
                st.rerun(scope="app")


@st.fragment
def landmark_controls(nodes, raw_graph, road_graph, navigable_landmarks, landmarks_hash):
    with st.container(key="landmark_wrap"):
        if st.session_state.nav_active and st.session_state.nav_plan:
            plan = st.session_state.nav_plan
            origin_name = html.escape(plan.get("origin", {}).get("name", "Start"))
            dest_name = html.escape(plan.get("destination_name", "Destination"))
            veh_name = html.escape(VEHICLE_LABELS.get(st.session_state.nav_vehicle, "Car"))

            with st.container(key="nav_active_bar"):
                c_info, c_end = st.columns([3.0, 1.0], gap="small", vertical_alignment="center")
                with c_info:
                    st.markdown(
                        f'<div class="nav-route-pill">'
                        f'  <span class="nav-route-txt"><b>{origin_name}</b> &rarr; <b>{dest_name}</b></span>'
                        f'  <span class="nav-veh-tag">{veh_name}</span>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with c_end:
                    if st.button("End Navigation", type="primary", use_container_width=True, key="btn_end_landmark"):
                        st.session_state.nav_active = False
                        st.session_state.nav_plan = None
                        st.session_state.nav_route = None
                        st.session_state.nav_legs_payload = None
                        st.rerun(scope="app")
        else:
            all_names = [item["name"] for item in navigable_landmarks]
            if "nav_vehicle_picker" not in st.session_state:
                st.session_state.nav_vehicle_picker = st.session_state.nav_vehicle

            with st.container(key="landmark_bar"):
                v_col, n1, n2, n3 = st.columns([0.95, 1.75, 1.75, 0.9], gap="small", vertical_alignment="center")
                with v_col:
                    nav_veh = st.selectbox(
                        "Navigation Vehicle",
                        options=["car", "motorcycle"],
                        format_func=lambda v: VEHICLE_LABELS[v],
                        label_visibility="collapsed",
                        key="nav_vehicle_picker",
                        on_change=_on_nav_vehicle_change,
                    )
                    st.session_state.nav_vehicle = nav_veh

                with n1:
                    if all_names:
                        default_from = (
                            st.session_state.nav_from
                            if st.session_state.nav_from in all_names
                            else (HUB_NAME if HUB_NAME in all_names else all_names[0])
                        )
                        st.session_state.nav_from = default_from
                        if "landmark_from_val" not in st.session_state or st.session_state.landmark_from_val not in all_names:
                            st.session_state.landmark_from_val = default_from
                        from_name = st.selectbox(
                            "From Landmark",
                            all_names,
                            format_func=lambda nm: f"From: {nm}",
                            label_visibility="collapsed",
                            key="landmark_from_val",
                            on_change=_on_nav_from_change,
                        )
                    else:
                        from_name = None
                        st.selectbox(
                            "From Landmark",
                            ["No landmarks available"],
                            disabled=True,
                            label_visibility="collapsed",
                            key="landmark_from_empty",
                        )

                with n2:
                    to_options = [nm for nm in all_names if nm != from_name] if from_name else []
                    if to_options:
                        default_to = st.session_state.nav_to if st.session_state.nav_to in to_options else to_options[0]
                        st.session_state.nav_to = default_to
                        if "landmark_to_val" not in st.session_state or st.session_state.landmark_to_val not in to_options:
                            st.session_state.landmark_to_val = default_to
                        to_name = st.selectbox(
                            "To Landmark",
                            to_options,
                            format_func=lambda nm: f"To: {nm}",
                            label_visibility="collapsed",
                            key="landmark_to_val",
                            on_change=_on_nav_to_change,
                        )
                    else:
                        to_name = None
                        st.selectbox(
                            "To Landmark",
                            ["No destination available"],
                            disabled=True,
                            label_visibility="collapsed",
                            key="landmark_to_empty",
                        )

                with n3:
                    if st.button(
                        "Navigate",
                        type="primary",
                        use_container_width=True,
                        disabled=(not from_name or not to_name),
                        key="btn_go_landmark",
                    ):
                        plan, route, legs_payload = plan_landmark_navigation(
                            road_graph, nodes, raw_graph, landmarks_hash.get(from_name), landmarks_hash.get(to_name)
                        )
                        if not route.get("reachable", True) or not legs_payload:
                            st.toast("No reachable route between selected landmarks.")
                        else:
                            st.session_state.nav_plan = plan
                            st.session_state.nav_route = route
                            st.session_state.nav_legs_payload = legs_payload
                            st.session_state.nav_active = True
                            st.rerun(scope="app")


landmarks_sig = LANDMARKS_PATH.stat().st_mtime_ns
(
    nodes, raw_graph, road_graph, get_dist,
    customer_homes, navigable_landmarks, landmarks_hash, hub_coords, hub_node, static_map_json
) = load_city_engine(landmarks_sig)

if "session_initialized" not in st.session_state:
    reset_stale_in_progress_orders()
    st.session_state.session_initialized = True

qp_mode = st.query_params.get("mode", "delivery")
qp_dveh = st.query_params.get("dveh", "car")
qp_nveh = st.query_params.get("nveh", "car")
qp_bsize_raw = st.query_params.get("bsize", "5")
try:
    qp_bsize = max(1, min(16, int(qp_bsize_raw)))
except (TypeError, ValueError):
    qp_bsize = 5

for key, default in [
    ("view", "live"),
    ("app_mode", qp_mode if qp_mode in ("delivery", "navigate") else "delivery"),
    ("stage", "idle"),
    ("delivery_vehicle", qp_dveh if qp_dveh in ("car", "motorcycle") else "car"),
    ("delivery_batch_size", qp_bsize),
    ("nav_vehicle", qp_nveh if qp_nveh in ("car", "motorcycle") else "car"),
    ("nav_from", HUB_NAME),
    ("nav_to", None),
    ("batch", []),
    ("plan", None),
    ("route", None),
    ("legs_payload", None),
    ("nav_active", False),
    ("nav_plan", None),
    ("nav_route", None),
    ("nav_legs_payload", None),
    ("pending_toast", None),
    ("dark_mode", st.query_params.get("theme", "light") == "dark"),
]:
    if key not in st.session_state:
        st.session_state[key] = default

if st.session_state.pending_toast:
    st.toast(st.session_state.pending_toast)
    st.session_state.pending_toast = None

orders_list, _ = get_orders_cached()
order_st, order_hash = ensure_order_indexes()
app_mode = st.session_state.app_mode
is_live = (st.session_state.view == "live")
dark = st.session_state.dark_mode
pending_count = len([o for o in orders_list if (o.get("status") or "pending") == "pending"])

bg_live    = "#0f131a" if dark else "#ffffff"
bg_orders  = "#0b0e14" if dark else "#f4f6f8"
card_bg    = "#141923" if dark else "#ffffff"
th_bg      = "#1c2433" if dark else "#eef2f6"
th_border  = "#2d3a4f" if dark else "#cbd5e1"
text_main  = "#f8fafc" if dark else "#111827"
text_sub   = "#94a3b8" if dark else "#475569"
btn_bg     = "#1e2533" if dark else "#f1f3f4"
btn_hov    = "#2a3446" if dark else "#e4e7ea"
pri_bg     = "#3b82f6" if dark else "#111827"
pri_hov    = "#2563eb" if dark else "#000000"
border_c   = "#242c3c" if dark else "#e2e8f0"
input_bg   = "#18202e" if dark else "#ffffff"
input_fg   = "#f8fafc" if dark else "#111827"
input_bd   = "#2d3748" if dark else "#cbd5e1"
menu_bg    = "#141923" if dark else "#ffffff"
menu_hov   = "#1e293b" if dark else "#f1f5f9"
mark_bg    = "#1e293b" if dark else "#111827"
mark_fg    = "#f8fafc" if dark else "#ffffff"
pill_bg    = "#161d2b" if dark else "#f8fafc"
theme_icon = "#fbbf24" if dark else "#111827"
toast_bg   = "#1e2533" if dark else "#ffffff"
toast_bd   = "#334155" if dark else "#cbd5e1"
toast_fg   = "#f8fafc" if dark else "#111827"

st.markdown(f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap');
  html, body, [class*="css"] {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
  #MainMenu, footer, header, [data-testid="stToolbar"] {{ visibility: hidden; display: none; }}
  div[data-testid="stElementContainer"]:has(style) {{ display: none !important; }}

  html, body, [data-testid="stAppViewContainer"], .stApp, [data-testid="stMain"] {{
    width: 100% !important; overflow-x: hidden !important;
    {"height: 100dvh !important; max-height: 100dvh !important; overflow-y: hidden !important;" if is_live else "min-height: 100dvh !important; overflow-y: auto !important;"}
  }}
  .stApp {{ background: {bg_live if is_live else bg_orders} !important; color: {text_main} !important; }}

  [data-testid="stMainBlockContainer"], .block-container {{
    padding: {"0.5rem 0 0 0" if is_live else "1.1rem 1.5rem 1.5rem 1.5rem"} !important;
    max-width: 100% !important; width: 100% !important; margin: 0 !important; overflow-x: hidden !important;
    {"height: 100dvh !important; max-height: 100dvh !important; overflow-y: hidden !important; display: flex !important; flex-direction: column !important;" if is_live else "height: auto !important;"}
  }}
  .block-container > div[data-testid="stVerticalBlock"] {{
    {"flex: 1 1 auto !important; height: 100% !important; width: 100% !important; min-height: 0 !important; display: flex !important; flex-direction: column !important; gap: 0.48rem !important;" if is_live else "gap: 0.85rem !important;"}
  }}

  {"div[data-testid='stElementContainer']:has(iframe) { flex: 1 1 0 !important; width: 100% !important; min-height: 0 !important; margin: 0 !important; padding: 0 !important; display: flex !important; flex-direction: column !important; }" if is_live else ""}
  {"div[data-testid='stElementContainer']:has(iframe) > iframe { flex: 1 1 auto !important; width: 100% !important; height: 100% !important; min-height: 0 !important; display: block !important; border: none !important; }" if is_live else ""}
  {".block-container > div[data-testid='stVerticalBlock'] > div[data-testid='stElementContainer']:last-child { position: fixed !important; top: -9999px !important; left: -9999px !important; width: 0 !important; height: 0 !important; min-height: 0 !important; overflow: hidden !important; opacity: 0 !important; pointer-events: none !important; flex: 0 0 0 !important; margin: 0 !important; padding: 0 !important; }" if is_live else ""}
  
  /* =========================================================
     LIVE MAP NAVBAR ONLY (SCOPED TO .st-key-live_header)
     Brand on left, controls & prominent buttons aligned right
     ========================================================= */
  .st-key-live_header [data-testid="stHorizontalBlock"] {{
    flex: 0 0 auto !important;
    width: 100% !important;
    padding: 0 1rem !important;
    gap: 0.5rem !important;
    align-items: center !important;
    flex-wrap: nowrap !important;
  }}
  .st-key-live_header [data-testid="stColumn"] [data-testid="stHorizontalBlock"] {{
    padding: 0 !important;
    gap: 0.42rem !important;
  }}

  /* Brand stays left; margin-right: auto pushes controls & buttons to the right */
  .st-key-live_header [data-testid="stColumn"]:has(.brand-lockup) {{
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
    margin-right: auto !important;
  }}

  .st-key-live_header [data-testid="stColumn"]:has(.st-key-mode_switch) {{
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
  }}

  /* Prominent Orders & + Add buttons: substantial width, fill extra space cleanly */
  .st-key-live_header [data-testid="stColumn"]:has(.st-key-btn_orders_live) {{
    flex: 0 1 114px !important;
    min-width: 98px !important;
    width: auto !important;
  }}
  .st-key-live_header [data-testid="stColumn"]:has(.st-key-btn_add_live) {{
    flex: 0 1 108px !important;
    min-width: 92px !important;
    width: auto !important;
  }}

  /* Live Theme button: strictly 38px circle, NEVER stretches */
  .st-key-live_header [data-testid="stColumn"]:has(.st-key-theme_btn_live) {{
    flex: 0 0 38px !important;
    width: 38px !important;
    min-width: 38px !important;
    max-width: 38px !important;
  }}
  .st-key-live_header .st-key-theme_btn_live div.stButton {{
    width: 38px !important;
  }}
  .st-key-live_header .st-key-theme_btn_live button {{
    min-height: 38px !important;
    height: 38px !important;
    min-width: 38px !important;
    width: 38px !important;
    max-width: 38px !important;
    padding: 0 !important;
  }}

  /* Live navbar buttons fill their column cleanly with no clipped text */
  .st-key-live_header div.stButton {{
    width: 100% !important;
  }}
  .st-key-live_header div.stButton > button {{
    width: 100% !important;
    min-height: 38px !important;
    padding: 0.36rem 0.92rem !important;
    white-space: nowrap !important;
  }}
  .st-key-live_header div.stButton > button p {{
    font-size: 0.82rem !important;
    white-space: nowrap !important;
    overflow: visible !important;
    text-overflow: clip !important;
  }}
  .st-key-live_header .st-key-btn_orders_live button,
  .st-key-live_header .st-key-btn_add_live button {{
    border-width: 1.5px !important;
  }}
  .st-key-live_header .st-key-btn_orders_live button p,
  .st-key-live_header .st-key-btn_add_live button p {{
    font-size: 0.85rem !important;
    font-weight: 700 !important;
  }}

  /* Right-aligned Dispatch controls container */
  .st-key-live_header [data-testid="stColumn"]:has(.st-key-dispatch_wrap) {{
    flex: 0 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
  }}
  .st-key-dispatch_wrap [data-testid="stHorizontalBlock"] {{
    justify-content: flex-end !important;
    flex-wrap: nowrap !important;
  }}
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-delivery_vehicle_picker) {{
    flex: 0 0 182px !important;
    width: 182px !important;
    min-width: 168px !important;
  }}
  /* Batch size (1x..16x): wide enough + tight inner padding so digits NEVER turn into "..." */
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-dynamic_batch_size) {{
    flex: 0 0 80px !important;
    width: 80px !important;
    min-width: 80px !important;
  }}
  .st-key-dynamic_batch_size div[data-baseweb="select"] > div {{
    padding-left: 5px !important;
    padding-right: 4px !important;
  }}
  .st-key-dynamic_batch_size div[data-baseweb="select"] > div > div:first-child {{
    padding-left: 4px !important;
    padding-right: 0 !important;
    overflow: visible !important;
  }}
  .st-key-dynamic_batch_size div[data-baseweb="select"] > div > div:last-child {{
    padding-left: 0 !important;
    padding-right: 2px !important;
  }}
  .st-key-dynamic_batch_size div[data-baseweb="select"] div[value],
  .st-key-dynamic_batch_size div[data-baseweb="select"] span {{
    overflow: visible !important;
    text-overflow: clip !important;
    white-space: nowrap !important;
  }}
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_receive_batch),
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_start_delivery),
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_release_batch),
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_complete_trip),
  .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_no_pending) {{
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
  }}

  /* Navigate controls container takes available free space so From / To names fit */
  .st-key-live_header [data-testid="stColumn"]:has(.st-key-landmark_wrap) {{
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
  }}
  .st-key-landmark_bar [data-testid="stHorizontalBlock"],
  .st-key-nav_active_bar [data-testid="stHorizontalBlock"] {{
    justify-content: flex-end !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 0.42rem !important;
  }}
  .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-nav_vehicle_picker) {{
    flex: 0 0 132px !important;
    width: 132px !important;
    min-width: 122px !important;
  }}
  .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_from_val),
  .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_from_empty),
  .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_to_val),
  .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_to_empty),
  .st-key-nav_active_bar [data-testid="stColumn"]:has(.nav-route-pill) {{
    flex: 1 1 0 !important;
    min-width: 0 !important;
  }}
  .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-btn_go_landmark),
  .st-key-nav_active_bar [data-testid="stColumn"]:has(.st-key-btn_end_landmark) {{
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
  }}

  /* Segmented Mode Switcher stays compact */
  .st-key-mode_switch {{
    background: {btn_bg};
    border: 1px solid {border_c};
    border-radius: 999px;
    padding: 3px;
    width: fit-content !important;
  }}
  .st-key-mode_switch [data-testid="stHorizontalBlock"] {{
    padding: 0 !important;
    gap: 2px !important;
    flex-wrap: nowrap !important;
    width: auto !important;
  }}
  .st-key-mode_switch [data-testid="stColumn"] {{
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
  }}
  .st-key-live_header .st-key-mode_switch div.stButton {{
    width: fit-content !important;
  }}
  .st-key-live_header .st-key-mode_switch div.stButton > button {{
    width: auto !important;
    min-height: 30px !important;
    padding: 0.16rem 0.78rem !important;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
  }}
  .st-key-live_header .st-key-mode_switch div.stButton > button:hover {{
    transform: none !important;
    background: {btn_hov} !important;
  }}
  .st-key-live_header .st-key-mode_switch div.stButton > button[kind="primary"] {{
    background: {pri_bg} !important;
    color: #ffffff !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.18) !important;
  }}

  /* Active Route Pill */
  .nav-route-pill {{
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    min-height: 38px; padding: 0 12px; border-radius: 11px;
    background: {pill_bg}; border: 1px solid {border_c};
    font-size: 0.8rem; color: {text_sub}; width: 100%; overflow: hidden;
  }}
  .nav-route-txt {{
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .nav-route-txt b {{ color: {text_main}; font-weight: 700; }}
  .nav-veh-tag {{
    flex: none; padding: 2px 8px; border-radius: 999px;
    background: {btn_bg}; border: 1px solid {border_c};
    color: {text_main}; font-size: 0.7rem; font-weight: 700;
  }}

  /* Medium widths (tablets / small laptops): wrapped buttons expand to fill free space */
  @media (max-width: 1180px) {{
    .st-key-live_header [data-testid="stHorizontalBlock"] {{
      flex-wrap: wrap !important;
      row-gap: 0.42rem !important;
    }}
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-btn_orders_live),
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-btn_add_live) {{
      flex: 1 1 110px !important;
    }}
  }}

  /* =========================================================
     COMPACT MOBILE NAVBAR (<= 640px, LIVE MAP ONLY)
     Action buttons fill available space cleanly; theme stays 34px
     ========================================================= */
  @media (max-width: 640px) {{
    .block-container {{ padding: {"0.45rem 0 0 0" if is_live else "0.95rem 0.9rem 1.2rem 0.9rem"} !important; }}

    .st-key-live_header [data-testid="stHorizontalBlock"] {{
      flex-direction: row !important;
      flex-wrap: wrap !important;
      row-gap: 0.38rem !important;
      column-gap: 0.38rem !important;
      padding: 0 0.55rem 0.12rem 0.55rem !important;
    }}
    /* Row 1: Brand (left) + Mode Switcher + 34px Theme Circle (right) */
    .st-key-live_header [data-testid="stColumn"]:has(.brand-lockup) {{
      order: 1 !important;
      flex: 1 1 auto !important;
      min-width: 0 !important;
      margin-right: auto !important;
    }}
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-mode_switch) {{
      order: 2 !important;
      flex: 0 0 auto !important;
      width: auto !important;
    }}
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-theme_btn_live) {{
      order: 3 !important;
      flex: 0 0 34px !important;
      width: 34px !important;
      min-width: 34px !important;
      max-width: 34px !important;
    }}
    .st-key-live_header .st-key-theme_btn_live div.stButton,
    .st-key-live_header .st-key-theme_btn_live button {{
      min-height: 34px !important;
      height: 34px !important;
      min-width: 34px !important;
      width: 34px !important;
      max-width: 34px !important;
    }}

    /* Row 2: Active Mode Controls (full row) */
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-dispatch_wrap),
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-landmark_wrap) {{
      order: 4 !important;
      flex: 1 1 100% !important;
      width: 100% !important;
    }}

    /* Row 3 (Delivery): Orders & + Add fill the full available row evenly (50% / 50%) */
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-btn_orders_live) {{
      order: 5 !important;
      flex: 1 1 0 !important;
      min-width: 0 !important;
      width: auto !important;
      margin-left: 0 !important;
    }}
    .st-key-live_header [data-testid="stColumn"]:has(.st-key-btn_add_live) {{
      order: 6 !important;
      flex: 1 1 0 !important;
      min-width: 0 !important;
      width: auto !important;
    }}

    /* Mobile Dispatch controls: fill the full row cleanly with zero wasted space */
    .st-key-dispatch_wrap [data-testid="stHorizontalBlock"] {{
      flex-wrap: wrap !important;
      justify-content: space-between !important;
      row-gap: 0.36rem !important;
      column-gap: 0.36rem !important;
    }}
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-delivery_vehicle_picker) {{
      flex: 1.35 1 128px !important;
      width: auto !important;
      min-width: 120px !important;
    }}
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-dynamic_batch_size) {{
      flex: 0 0 76px !important;
      width: 76px !important;
      min-width: 76px !important;
    }}
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_receive_batch),
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_start_delivery),
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_release_batch),
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_complete_trip),
    .st-key-dispatch_wrap [data-testid="stColumn"]:has(.st-key-btn_no_pending) {{
      flex: 1 1 115px !important;
      width: auto !important;
      min-width: 105px !important;
    }}
    .st-key-live_header div[data-baseweb="select"] > div {{
      min-height: 35px !important;
    }}
    .st-key-live_header div[data-baseweb="select"] span,
    .st-key-live_header div[data-baseweb="select"] div[value] {{
      font-size: 0.77rem !important;
    }}

    /* Mobile Landmark controls: From & To fill row 2; Vehicle & Navigate fill row 3 */
    .st-key-landmark_bar [data-testid="stHorizontalBlock"] {{
      flex-wrap: wrap !important;
      row-gap: 0.36rem !important;
      column-gap: 0.36rem !important;
    }}
    .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_from_val),
    .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_from_empty) {{
      order: 1 !important;
      flex: 1 1 46% !important;
      min-width: 0 !important;
    }}
    .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_to_val),
    .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-landmark_to_empty) {{
      order: 2 !important;
      flex: 1 1 46% !important;
      min-width: 0 !important;
    }}
    .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-nav_vehicle_picker) {{
      order: 3 !important;
      flex: 1 1 0 !important;
      width: auto !important;
      min-width: 118px !important;
    }}
    .st-key-landmark_bar [data-testid="stColumn"]:has(.st-key-btn_go_landmark) {{
      order: 4 !important;
      flex: 1 1 0 !important;
      width: auto !important;
      min-width: 105px !important;
    }}

    .st-key-live_header .st-key-mode_switch div.stButton > button {{
      min-height: 27px !important;
      padding: 0.14rem 0.56rem !important;
    }}
    .st-key-live_header .st-key-mode_switch div.stButton > button p {{
      font-size: 0.72rem !important;
    }}
    .st-key-live_header div.stButton > button {{
      padding: 0.28rem 0.74rem !important;
      min-height: 36px !important;
    }}
    .st-key-live_header div.stButton > button p {{
      font-size: 0.78rem !important;
    }}
    .st-key-live_header .st-key-btn_orders_live button,
    .st-key-live_header .st-key-btn_add_live button {{
      min-height: 37px !important;
      padding: 0.34rem 0.9rem !important;
    }}
    .st-key-live_header .st-key-btn_orders_live button p,
    .st-key-live_header .st-key-btn_add_live button p {{
      font-size: 0.82rem !important;
    }}
    .st-key-live_header .brand-lockup {{
      width: auto; gap: 6px; min-height: 32px; padding: 0;
    }}
    .st-key-live_header .brand-mark {{
      width: 25px; height: 25px; border-radius: 7px;
    }}
    .st-key-live_header .brand-title {{
      font-size: 0.86rem;
    }}
    .st-key-live_header .brand-sub {{
      display: none;
    }}
    .st-key-live_header .queue-pill {{
      margin-left: 2px; font-size: 0.68rem; padding: 2px 6px;
    }}
    .st-key-live_header .queue-pill .q-word {{
      display: none;
    }}
  }}

  /* =========================================================
     SHARED & ORDER MANAGEMENT STYLES (UNTOUCHED ORIGINAL)
     ========================================================= */
  label, p {{ color: {text_main} !important; }}

  div[data-testid="stToast"],
  div[data-testid="stToastContainer"] div[data-testid="stToast"] {{
    background-color: {toast_bg} !important;
    border: 1px solid {toast_bd} !important;
    border-radius: 12px !important;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35) !important;
  }}
  div[data-testid="stToast"] *,
  div[data-testid="stToast"] p {{
    color: {toast_fg} !important;
    -webkit-text-fill-color: {toast_fg} !important;
    font-weight: 600 !important;
  }}
  div[data-testid="stToast"] svg {{ fill: {toast_fg} !important; }}

  div[data-testid="stTooltipContent"],
  div[data-testid="stTooltipContent"] *,
  div[data-testid="stTooltipContent"] p,
  div[data-baseweb="tooltip"] *,
  div[data-baseweb="popover"] [data-testid="stTooltipContent"] * {{
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
    font-weight: 600 !important;
  }}

  div[data-testid="stAlert"],
  div[data-testid="stAlertContainer"] {{
    background-color: #fef3c7 !important;
    border: 1px solid #f59e0b !important;
    border-radius: 12px !important;
  }}
  div[data-testid="stAlert"] *,
  div[data-testid="stAlertContainer"] * {{
    color: #111827 !important;
    font-weight: 600 !important;
  }}

  /* Theme-adaptive inputs & selectboxes */
  div[data-baseweb="input"] > div,
  div[data-baseweb="base-input"],
  div[data-baseweb="select"] > div {{
    background-color: {input_bg} !important;
    border: 1px solid {input_bd} !important;
    border-radius: 11px !important;
    color: {input_fg} !important;
    min-height: 38px !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
  }}
  div[data-baseweb="select"] > div:hover,
  div[data-baseweb="input"] > div:hover {{
    border-color: {"#475569" if dark else "#94a3b8"} !important;
  }}
  div[data-baseweb="select"] span,
  div[data-baseweb="select"] div[value],
  div[data-baseweb="input"] input,
  div[data-baseweb="select"] input {{
    background-color: transparent !important;
    color: {input_fg} !important;
    -webkit-text-fill-color: {input_fg} !important;
    caret-color: {input_fg} !important;
    font-weight: 600 !important;
    font-size: 0.82rem !important;
  }}
  div[data-baseweb="select"] svg {{
    fill: {text_sub} !important;
    color: {text_sub} !important;
  }}
  div[data-baseweb="input"] input::placeholder {{
    color: {text_sub} !important;
    -webkit-text-fill-color: {text_sub} !important;
  }}

  /* Dropdown popover menu */
  /* Horizontal scroll inside closed From & To boxes (no empty trailing space) */
  .st-key-landmark_from_val div[data-baseweb="select"] > div > div:first-child,
  .st-key-landmark_to_val div[data-baseweb="select"] > div > div:first-child {{
    overflow-x: auto !important;
    overflow-y: hidden !important;
    flex-wrap: nowrap !important;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
  }}
  .st-key-landmark_from_val div[data-baseweb="select"] > div > div:first-child::-webkit-scrollbar,
  .st-key-landmark_to_val div[data-baseweb="select"] > div > div:first-child::-webkit-scrollbar {{
    display: none;
  }}
  .st-key-landmark_from_val div[data-baseweb="select"] > div > div:first-child > div:not(:has(input)),
  .st-key-landmark_to_val div[data-baseweb="select"] > div > div:first-child > div:not(:has(input)),
  .st-key-landmark_from_val div[data-baseweb="select"] div[value],
  .st-key-landmark_to_val div[data-baseweb="select"] div[value] {{
    overflow: visible !important;
    text-overflow: clip !important;
    white-space: nowrap !important;
    max-width: none !important;
    flex: 0 0 auto !important;
  }}
  .st-key-landmark_from_val div[data-baseweb="select"] > div > div:first-child > div:has(input):not(:focus-within),
  .st-key-landmark_to_val div[data-baseweb="select"] > div > div:first-child > div:has(input):not(:focus-within) {{
    flex: 0 0 1px !important;
    width: 1px !important;
    min-width: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
  }}

  /* Slim scrollbar for dropdown popover */
  div[data-baseweb="popover"] [data-testid="stSelectboxVirtualDropdown"],
  div[data-baseweb="popover"] ul[role="listbox"],
  div[data-baseweb="menu"] {{
    scrollbar-width: thin;
    scrollbar-color: {"#475569 #141923" if dark else "#94a3b8 #f1f5f9"};
  }}
  div[data-baseweb="popover"] ul[role="listbox"],
  div[data-baseweb="menu"] {{
    background-color: {menu_bg} !important;
    border: 1px solid {border_c} !important;
    border-radius: 12px !important;
    box-shadow: 0 10px 28px rgba(0, 0, 0, {"0.5" if dark else "0.14"}) !important;
  }}
  div[data-baseweb="popover"] ul[role="listbox"] li,
  div[data-baseweb="menu"] li {{
    background-color: {menu_bg} !important;
    color: {text_main} !important;
    font-size: 0.83rem !important;
    font-weight: 500 !important;
  }}
  div[data-baseweb="popover"] ul[role="listbox"] li:hover,
  div[data-baseweb="popover"] ul[role="listbox"] li[aria-selected="true"] {{
    background-color: {menu_hov} !important;
    color: {text_main} !important;
  }}

  /* Add Order Dialog stays clean white with high-contrast controls */
  div[role="dialog"] > div,
  div[data-testid="stDialog"] > div > div {{
    background-color: #ffffff !important;
    color: #111827 !important;
    border-radius: 16px !important;
  }}
  div[role="dialog"] h1, div[role="dialog"] h2, div[role="dialog"] h3,
  div[role="dialog"] h4, div[role="dialog"] h5, div[role="dialog"] h6,
  div[role="dialog"] label, div[role="dialog"] p, div[role="dialog"] span,
  div[data-testid="stDialog"] h2,
  div[data-testid="stDialog"] [data-testid="stWidgetLabel"],
  div[data-testid="stDialog"] [data-testid="stWidgetLabel"] * {{
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
  }}
  div[role="dialog"] div[data-baseweb="select"] > div,
  div[data-testid="stDialog"] div[data-baseweb="select"] > div {{
    background-color: #ffffff !important;
    border-color: #cbd5e1 !important;
    color: #111827 !important;
  }}
  div[role="dialog"] div[data-baseweb="select"] span,
  div[role="dialog"] div[data-baseweb="select"] input {{
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
  }}
  div[role="dialog"] button[kind="primary"],
  div[role="dialog"] button[kind="primary"] * {{
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
  }}

  div.stButton > button {{
    border-radius: 999px !important; font-weight: 700 !important; min-height: 38px !important; padding: 0.35rem 0.65rem !important;
    background: {btn_bg} !important; color: {text_main} !important; border: 1px solid {border_c} !important;
    transition: all 0.15s ease !important; white-space: nowrap; overflow: hidden;
  }}
  div.stButton > button p {{ color: inherit !important; font-weight: 700; font-size: clamp(0.72rem, 0.92vw, 0.82rem) !important; overflow: hidden; text-overflow: ellipsis; }}
  div.stButton > button:hover {{ background: {btn_hov} !important; transform: translateY(-1px); }}
  div.stButton > button[kind="primary"] {{ background: {pri_bg} !important; color: #ffffff !important; border-color: transparent !important; box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22); }}
  div.stButton > button[kind="primary"]:hover {{ background: {pri_hov} !important; }}
  div.stButton > button:disabled {{ opacity: 0.45; box-shadow: none; }}

  [class*="st-key-theme_btn"] button,
  [class*="st-key-theme_btn"] button:hover,
  [class*="st-key-theme_btn"] button:focus,
  [class*="st-key-theme_btn"] button:focus-visible,
  [class*="st-key-theme_btn"] button:active {{
    background: {btn_bg} !important;
    background-color: {btn_bg} !important;
    border: 1px solid {border_c} !important;
    border-radius: 999px !important;
    min-height: 38px !important;
    min-width: 38px !important;
    padding: 0 !important;
    box-shadow: none !important;
    outline: none !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
  }}
  [class*="st-key-theme_btn"] button:hover,
  [class*="st-key-theme_btn"] button:active {{ background: {btn_hov} !important; background-color: {btn_hov} !important; }}
  [class*="st-key-theme_btn"] button *,
  [class*="st-key-theme_btn"] button p,
  [class*="st-key-theme_btn"] button span,
  [class*="st-key-theme_btn"] [data-testid="stIconMaterial"] {{
    color: {theme_icon} !important;
    -webkit-text-fill-color: {theme_icon} !important;
    font-size: 1.3rem !important;
    line-height: 1 !important;
    margin: 0 !important;
    opacity: 1 !important;
  }}

  div.stFormSubmitButton > button {{ border-radius: 999px !important; min-height: 38px !important; background: {pri_bg} !important; border: none !important; }}
  div.stFormSubmitButton > button p {{ color: #ffffff !important; font-weight: 700; }}

  .st-key-orders_header [data-testid="stHorizontalBlock"] {{ gap: 0.65rem !important; align-items: center !important; }}
  .st-key-order_actions [data-testid="stHorizontalBlock"], [data-testid="stForm"] [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 0.65rem !important; align-items: flex-end !important; }}
  .st-key-order_actions [data-testid="stColumn"], [data-testid="stForm"] [data-testid="stColumn"] {{ min-width: 0 !important; }}
  [data-testid="stForm"] [data-testid="stColumn"]:last-child {{ flex: 0 0 120px !important; }}

  @media (max-width: 640px) {{
    .st-key-orders_header [data-testid="stHorizontalBlock"] {{ flex-direction: row !important; flex-wrap: wrap !important; row-gap: 0.85rem !important; column-gap: 0.5rem !important; }}
    .st-key-orders_header [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; width: auto !important; }}
    .st-key-orders_header [data-testid="stColumn"]:first-child {{ flex-basis: 100% !important; margin-bottom: 0.3rem !important; }}
    .st-key-order_actions [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; gap: 0.5rem !important; }}
    .st-key-order_actions [data-testid="stColumn"] {{ flex: 1 1 46% !important; width: auto !important; }}
    [data-testid="stForm"] [data-testid="stColumn"]:first-child {{ flex: 1 1 0 !important; width: auto !important; }}
    [data-testid="stForm"] [data-testid="stColumn"]:last-child {{ flex: 0 0 92px !important; }}
    .kpis {{ gap: 8px; }} .kpi {{ padding: 10px 12px; }} .kpi b {{ font-size: 1.25rem; }}
    .orders th, .orders td {{ padding: 9px 8px; font-size: 0.76rem; }}
  }}

  /* Dispatch Brand Lockup */
  [data-testid="stHorizontalBlock"] [data-testid="stMarkdownContainer"] {{ margin: 0 !important; padding: 0 !important; display: flex; align-items: center; overflow: visible !important; }}
  .brand-lockup {{
    display: flex; align-items: center; gap: 10px; min-height: 38px;
    padding: 0 4px 0 2px; white-space: nowrap; overflow: visible;
  }}
  .brand-mark {{
    width: 30px; height: 30px; flex: none; border-radius: 8px;
    background: {mark_bg}; color: {mark_fg};
    border: 1px solid {border_c};
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.16);
  }}
  .brand-text {{ display: flex; flex-direction: column; justify-content: center; line-height: 1.08; }}
  .brand-title {{
    font-size: 1.02rem; font-weight: 800; color: {text_main};
    letter-spacing: -0.03em;
  }}
  .brand-sub {{
    font-size: 0.62rem; font-weight: 700; color: {text_sub};
    letter-spacing: 0.06em; text-transform: uppercase; margin-top: 2px;
  }}
  .queue-pill {{
    display: inline-flex; align-items: center; gap: 5px;
    margin-left: 6px; padding: 4px 9px; border-radius: 7px;
    background: {pill_bg}; border: 1px solid {border_c};
    font-size: 0.71rem; font-weight: 600; color: {text_sub};
    font-variant-numeric: tabular-nums; flex: none;
  }}
  .queue-pill b {{ color: {text_main}; font-weight: 800; }}
  .queue-pill::before {{
    content: ""; width: 6px; height: 6px; border-radius: 50%;
    background: #10b981; flex: none;
  }}
  @media (max-width: 640px) {{
    .st-key-orders_header .brand-lockup {{ width: 100%; justify-content: flex-start; min-height: 32px; padding: 0 2px; }}
    .st-key-orders_header .brand-mark {{ width: 28px; height: 28px; }}
    .st-key-orders_header .brand-title {{ font-size: 0.96rem; }}
  }}

  .kpis {{ display: flex; gap: 12px; margin-bottom: 0.5rem; }}
  .kpi {{ flex: 1; background: {card_bg}; border: 1px solid {border_c}; border-radius: 16px; padding: 12px 16px; box-shadow: 0 2px 10px rgba(0,0,0,.06); }}
  .kpi b {{ display: block; font-size: 1.5rem; color: {text_main}; }}
  .kpi span {{ font-size: 0.78rem; color: {text_sub}; font-weight: 600; }}

  .orders {{ margin-bottom: 0.75rem; max-height: 430px; overflow-y: auto; overflow-x: auto; background: {card_bg}; border: 1px solid {border_c}; border-radius: 16px; box-shadow: 0 2px 10px rgba(0,0,0,.06); }}
  .orders table {{ width: 100%; border-collapse: collapse; margin: 0; }}
  .orders th {{ position: sticky; top: 0; z-index: 2; background: {th_bg}; text-align: left; font-size: 0.73rem; font-weight: 800; letter-spacing: 0.05em; color: {text_sub}; text-transform: uppercase; padding: 12px 14px; border: none; border-bottom: 2px solid {th_border}; }}
  .orders td {{ padding: 11px 14px; font-size: 0.85rem; color: {text_main}; border: none; border-bottom: 1px solid {border_c}; }}
  .orders tr:hover td {{ background: {"rgba(255,255,255,0.03)" if dark else "#f8fafd"}; }}
  .tag {{ font-size: 0.72rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; white-space: nowrap; background: #eef0f3; color: #374151; }}
  .p1 {{ background: #fce8e6; color: #c5221f; }} .p2 {{ background: #fef0d6; color: #a35200; }}
  .p3, .delivered {{ background: #e6f4ea; color: #137333; }}
  .pending {{ background: #fef7e0; color: #8a6100; }} .in-progress {{ background: #e8f0fe; color: #1967d2; }}
</style>
""", unsafe_allow_html=True)


def render_orders_table(rows):
    base_cols = ["order_id", "name", "priority", "status"]
    cols = base_cols + [k for k in dict.fromkeys(k for r in rows for k in r) if k not in base_cols]

    def cell(col, value):
        text = html.escape(str("" if value is None else value))
        if col == "priority":
            label = {1: "Urgent", 2: "High", 3: "Normal"}.get(value, text)
            return f'<span class="tag p{text}">{label}</span>'
        if col == "status":
            text = text or "pending"
            return f'<span class="tag {text.replace(" ", "-")}">{text}</span>'
        return text

    head = "".join(f"<th>{html.escape(c.replace('_', ' '))}</th>" for c in cols)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell(c, r.get(c))}</td>" for c in cols) + "</tr>" for r in rows
    ) or f'<tr><td colspan="{len(cols)}">No orders to show.</td></tr>'
    st.markdown(f'<div class="orders"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>',
                unsafe_allow_html=True)


# ==========================================================
# VIEW 1: LIVE DISPATCH MAP (MODE-BASED: DELIVERY vs NAVIGATE)
# ==========================================================
if is_live:
    with st.container(key="live_header"):
        if app_mode == "delivery":
            c_brand, c_mode, c_act, c_ord, c_add, c_theme = st.columns(
                [1.8, 1.0, 2.6, 0.85, 0.85, 0.35], gap="small", vertical_alignment="center"
            )
            with c_brand:
                st.markdown(
                    f'<div class="brand-lockup">'
                    f'  <div style="display:flex;align-items:center;gap:10px;">'
                    f'    <div class="brand-mark" aria-hidden="true">'
                    f'      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
                    f'        <circle cx="6" cy="18" r="2.5"></circle>'
                    f'        <circle cx="18" cy="6" r="2.5"></circle>'
                    f'        <path d="M6 15.5V13a3 3 0 0 1 3-3h6a3 3 0 0 0 3-3V8.5"></path>'
                    f'      </svg>'
                    f'    </div>'
                    f'    <div class="brand-text">'
                    f'      <div class="brand-title">City Navigator</div>'
                    f'      <div class="brand-sub">Fifth Settlement &bull; Dispatch</div>'
                    f'    </div>'
                    f'  </div>'
                    f'  <div class="queue-pill"><b>{pending_count}</b><span class="q-word">queued</span></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            with c_mode:
                render_mode_switcher()
            with c_act:
                dispatch_controls(nodes, raw_graph, road_graph, get_dist, hub_coords, pending_count)
            with c_ord:
                if st.button("Orders", key="btn_orders_live", use_container_width=True):
                    st.session_state.view = "orders"
                    st.rerun()
            with c_add:
                add_order_trigger(customer_homes, label="+ Add", key="btn_add_live", full_width=True)
            with c_theme:
                theme_button("theme_btn_live", full_width=False)

        else:
            c_brand, c_mode, c_nav, c_theme = st.columns(
                [1.4, 1.0, 4.4, 0.35], gap="small", vertical_alignment="center"
            )
            with c_brand:
                st.markdown(
                    '<div class="brand-lockup">'
                    '  <div style="display:flex;align-items:center;gap:10px;">'
                    '    <div class="brand-mark" aria-hidden="true">'
                    '      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
                    '        <circle cx="6" cy="18" r="2.5"></circle>'
                    '        <circle cx="18" cy="6" r="2.5"></circle>'
                    '        <path d="M6 15.5V13a3 3 0 0 1 3-3h6a3 3 0 0 0 3-3V8.5"></path>'
                    '      </svg>'
                    '    </div>'
                    '    <div class="brand-text">'
                    '      <div class="brand-title">City Navigator</div>'
                    '      <div class="brand-sub">Fifth Settlement &bull; Navigation</div>'
                    '    </div>'
                    '  </div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
            with c_mode:
                render_mode_switcher()
            with c_nav:
                landmark_controls(nodes, raw_graph, road_graph, navigable_landmarks, landmarks_hash)
            with c_theme:
                theme_button("theme_btn_live", full_width=False)

    if app_mode == "delivery":
        render_navigation_map(
            static_map_json,
            stage=st.session_state.stage,
            batch=st.session_state.batch,
            plan=st.session_state.plan,
            legs_payload=st.session_state.legs_payload,
            pending_count=pending_count,
            dark_mode=dark,
            nav_mode="delivery",
            vehicle=st.session_state.delivery_vehicle,
        )
    else:
        render_navigation_map(
            static_map_json,
            stage="delivering" if st.session_state.nav_active else "idle",
            batch=[],
            plan=st.session_state.nav_plan if st.session_state.nav_active else None,
            legs_payload=st.session_state.nav_legs_payload if st.session_state.nav_active else [],
            pending_count=pending_count,
            dark_mode=dark,
            nav_mode="landmark",
            vehicle=st.session_state.nav_vehicle,
        )

else:
    # ==========================================================
    # VIEW 2: ORDER MANAGEMENT (Persistent BinarySearchST + HashTable + Merge Sort)
    # ==========================================================
    h1, h2, h3, h4 = st.container(key="orders_header").columns(
        [3.0, 1.0, 1.0, 0.8], gap="small", vertical_alignment="center"
    )
    with h1:
        st.markdown(
            '<div class="brand-lockup">'
            '  <div class="brand-mark" aria-hidden="true">'
            '    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
            '      <line x1="8" y1="6" x2="21" y2="6"></line>'
            '      <line x1="8" y1="12" x2="21" y2="12"></line>'
            '      <line x1="8" y1="18" x2="21" y2="18"></line>'
            '      <circle cx="4" cy="6" r="1.2" fill="currentColor"></circle>'
            '      <circle cx="4" cy="12" r="1.2" fill="currentColor"></circle>'
            '      <circle cx="4" cy="18" r="1.2" fill="currentColor"></circle>'
            '    </svg>'
            '  </div>'
            '  <div class="brand-title">Order Management</div>'
            '</div>',
            unsafe_allow_html=True,
        )
    with h2:
        add_order_trigger(customer_homes, label="+ Add Order")
    with h3:
        if st.button("Back to Map", type="primary", use_container_width=True):
            st.session_state.view = "live"
            st.rerun()
    with h4:
        theme_button("theme_btn_orders")

    counts = {s: sum((o.get("status") or "pending") == s for o in orders_list)
              for s in ("pending", "in progress", "delivered")}
    st.markdown(
        '<div class="kpis">' + "".join(
            f'<div class="kpi"><b>{n}</b><span>{s.title()}</span></div>' for s, n in counts.items()
        ) + "</div>",
        unsafe_allow_html=True,
    )

    all_ids = list(order_st.keys() or [])
    all_orders = [order_hash.get(k) for k in all_ids]

    sort_by = st.radio("Display Order", ["Order ID", "Priority"], horizontal=True)

    with st.form("order_search", border=False):
        s1, s2 = st.columns([4, 1], vertical_alignment="bottom")
        with s1:
            search_q = st.text_input("Search by Order ID", placeholder="e.g. 101").strip()
        with s2:
            st.form_submit_button("Search", use_container_width=True)

    if search_q.isdigit():
        found = order_hash.get(int(search_q))
        displayed = [found] if found else []
        if not found:
            st.warning(f"Order #{search_q} not found.")
    else:
        if search_q:
            st.warning("Order ID must be a number.")
        displayed = all_orders
        if sort_by == "Priority":
            prio_pairs = [(o["priority"], o["order_id"]) for o in all_orders]
            sorted_res = merge_sort(prio_pairs)
            if sorted_res is not None:
                prio_pairs = sorted_res
            displayed = [order_hash.get(oid) for _, oid in prio_pairs]

    render_orders_table(displayed)

    if orders_list:
        e1, e2, e3, e4 = st.container(key="order_actions").columns(
            [1, 1.4, 1, 1], vertical_alignment="bottom"
        )
        with e1:
            sel_id = st.selectbox("Order ID", all_ids)
        sel_order = order_hash.get(sel_id)
        statuses = ["pending", "in progress", "delivered"]
        cur_status = sel_order.get("status", "pending")
        with e2:
            new_status = st.selectbox(
                "Status", statuses, index=statuses.index(cur_status) if cur_status in statuses else 0
            )
        with e3:
            if st.button("Update Status", type="primary", use_container_width=True):
                update_order_status(sel_id, new_status)
                st.session_state.pending_toast = f"Order #{sel_id} updated to {new_status}."
                st.rerun()
        with e4:
            if st.button("Cancel Order", use_container_width=True):
                delete_order(sel_id)
                st.session_state.pending_toast = f"Order #{sel_id} cancelled."
                st.rerun()
import json
import math
import re


class DirectedGraph:
    def __init__(self):
        self.nodes = {}
        self.adj = {}
        self.landmarks = {}

    def add_node(self, node_id, lat, lon, data=None):
        if node_id is None:
            return
        info = {"lat": lat, "lon": lon}
        if data:
            info.update(data)
        self.nodes[node_id] = info
        self.adj.setdefault(node_id, [])

    def add_edge(self, u, v, weight, road_name="", oneway=True, edge_id=None):
        self.adj.setdefault(u, [])
        self.adj.setdefault(v, [])
        self.adj[u].append({
            "to": v,
            "weight": weight,
            "road_name": road_name,
            "oneway": oneway,
            "edge_id": edge_id,
        })

    def get_neighbors(self, node_id):
        return self.adj.get(node_id, [])

    def has_node(self, node_id):
        return node_id in self.nodes

    def get_landmark_node(self, landmark_id):
        lm = self.landmarks.get(landmark_id)
        return lm.get("nearest_node_id") if lm else None

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2):
        r = 6371000.0
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)

        a = (
            math.sin(dphi * 0.5) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda * 0.5) ** 2
        )
        return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    @staticmethod
    def _extract_node_id(loc):
        for key in ("id", "node_id"):
            if loc.get(key) is not None:
                return loc[key]
        match = re.search(r"(\d+)$", str(loc.get("name", "")))
        return int(match.group(1)) if match else None

    def load_from_files(self, locations_path, roads_path, landmarks_path=None):
        with open(locations_path, "r", encoding="utf-8") as f:
            locations_data = json.load(f)

        items = locations_data.values() if isinstance(locations_data, dict) else locations_data
        for loc in items:
            node_id = self._extract_node_id(loc)
            self.add_node(node_id, loc["lat"], loc["lon"], loc)

        with open(roads_path, "r", encoding="utf-8") as f:
            roads_data = json.load(f)

        nodes = self.nodes
        for road in roads_data:
            u, v = road.get("from"), road.get("to")
            if u is None or v is None:
                continue

            weight = road.get("weight")
            if weight is None and u in nodes and v in nodes:
                n1, n2 = nodes[u], nodes[v]
                weight = round(self.haversine(n1["lat"], n1["lon"], n2["lat"], n2["lon"]), 2)

            road_name = road.get("name", "")
            oneway = road.get("oneway", True)
            edge_id = road.get("id")

            self.add_edge(u, v, weight, road_name, oneway, edge_id)
            if not oneway:
                self.add_edge(v, u, weight, road_name, oneway, edge_id)

        if landmarks_path:
            with open(landmarks_path, "r", encoding="utf-8") as f:
                landmarks_data = json.load(f)
            self.landmarks = {lm["id"]: lm for lm in landmarks_data}


if __name__ == "__main__":
    g = DirectedGraph()
    g.load_from_files(
        "data/processed/locations.json",
        "data/processed/existing_roads.json",
        "data/processed/landmarks.json",
    )
    print("Nodes:", len(g.nodes), "| Landmarks:", len(g.landmarks))
    with_neighbors = [n for n in g.nodes if g.get_neighbors(n)]
    print("Nodes with neighbors:", len(with_neighbors))
    for n in with_neighbors[:5]:
        print(f"Node {n} -> {g.get_neighbors(n)}")
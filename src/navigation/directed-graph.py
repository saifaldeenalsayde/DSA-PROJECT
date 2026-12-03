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
        node_info = {"lat": lat, "lon": lon}
        if data:
            node_info.update(data)
        self.nodes[node_id] = node_info
        if node_id not in self.adj:
            self.adj[node_id] = []

    def add_edge(self, u, v, weight, road_name="", oneway=True, edge_id=None):
        if u not in self.adj:
            self.adj[u] = []
        if v not in self.adj:
            self.adj[v] = []

        self.adj[u].append({
            "to": v,
            "weight": weight,
            "road_name": road_name,
            "oneway": oneway,
            "edge_id": edge_id
        })

    def get_neighbors(self, node_id):
        return self.adj.get(node_id, [])

    def has_node(self, node_id):
        return node_id in self.nodes

    def get_landmark_node(self, landmark_id):
        landmark = self.landmarks.get(landmark_id)
        if landmark:
            return landmark.get("nearest_node_id")
        return None

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2):
        r = 6371000
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)

        a = (
            math.sin(dphi / 2) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
        )
        return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    @staticmethod
    def _extract_node_id(loc):
        if "id" in loc and loc["id"] is not None:
            return loc["id"]
        if "node_id" in loc and loc["node_id"] is not None:
            return loc["node_id"]
        name = loc.get("name", "")
        match = re.search(r"(\d+)$", str(name))
        if match:
            return int(match.group(1))
        return None

    def load_from_files(self, locations_path, roads_path, landmarks_path=None):
        with open(locations_path, "r", encoding="utf-8") as f:
            locations_data = json.load(f)

        items = locations_data.values() if isinstance(locations_data, dict) else locations_data
        for loc in items:
            node_id = self._extract_node_id(loc)
            self.add_node(node_id, loc["lat"], loc["lon"], loc)

        with open(roads_path, "r", encoding="utf-8") as f:
            roads_data = json.load(f)

        for road in roads_data:
            u = road.get("from")
            v = road.get("to")
            if u is None or v is None:
                continue

            weight = road.get("weight")
            if weight is None and u in self.nodes and v in self.nodes:
                n1, n2 = self.nodes[u], self.nodes[v]
                weight = round(self.haversine(n1["lat"], n1["lon"], n2["lat"], n2["lon"]), 2)

            road_name = road.get("name", "")
            oneway = road.get("oneway", True)
            edge_id = road.get("id")

            self.add_edge(u, v, weight, road_name=road_name, oneway=oneway, edge_id=edge_id)
            if not oneway:
                self.add_edge(v, u, weight, road_name=road_name, oneway=oneway, edge_id=edge_id)

        if landmarks_path:
            with open(landmarks_path, "r", encoding="utf-8") as f:
                landmarks_data = json.load(f)
            for lm in landmarks_data:
                self.landmarks[lm["id"]] = lm
if __name__ == "__main__":
    g = DirectedGraph()
    g.load_from_files(
        "data/processed/locations.json",
        "data/processed/existing_roads.json",
        "data/processed/landmarks.json",
    )
    print("Nodes count:", len(g.nodes))
    print("Landmarks count:", len(g.landmarks))
    first_node = next(iter(g.nodes), None)
    print("First node:", first_node, "Neighbors:", len(g.get_neighbors(first_node)))
    nodes_with_neighbors = [n for n in g.nodes if len(g.get_neighbors(n)) > 0]
    print("Nodes with neighbors count:", len(nodes_with_neighbors))
    for n in nodes_with_neighbors:
        print(f"Node {n} -> {g.get_neighbors(n)}")
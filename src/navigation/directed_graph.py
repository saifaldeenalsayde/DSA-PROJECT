import json
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.optimization.weighted_graph import Bag

class DirectedEdge:
    def __init__(self, v, w, weight, road_name=""):
        self.v = v
        self.w = w
        self.weight = weight
        self.road_name = road_name
    def from_vertex(self):
        return self.v
    def to_vertex(self):
        return self.w

class DirectedGraph:
    def __init__(self, V=0):
        self.V = V
        self.E = 0
        self.adj = [Bag() for i in range(V)]
        self.nodes = {}
        self.landmarks = {}
    def add_edge(self, e):
        v = e.from_vertex()
        self.adj[v].add(e)
        self.E += 1
    def get_neighbors(self, v):
        return self.adj[v]
    def has_node(self, node_id):
        return node_id in self.nodes
    def get_landmark_node(self, landmark_id):
        if landmark_id in self.landmarks:
            return self.landmarks[landmark_id]["nearest_node_id"]
        return None
    def load_from_files(self, locations_path, roads_path, landmarks_path=None):
        with open(locations_path, "r", encoding="utf-8") as f:
            locations_data = json.load(f)
        self.V = len(locations_data)
        self.E = 0
        self.adj = [Bag() for i in range(self.V)]
        self.nodes = {}
        for loc in locations_data:
            self.nodes[loc["id"]] = loc
        with open(roads_path, "r", encoding="utf-8") as f:
            roads_data = json.load(f)
        for road in roads_data:
            u = road["from"]
            v = road["to"]
            w = road["weight"]
            name = road.get("name", "")
            self.add_edge(DirectedEdge(u, v, w, name))
            if not road.get("oneway", True):
                self.add_edge(DirectedEdge(v, u, w, name))
        if landmarks_path is not None:
            with open(landmarks_path, "r", encoding="utf-8") as f:
                landmarks_data = json.load(f)
            self.landmarks = {}
            for lm in landmarks_data:
                self.landmarks[lm["id"]] = lm

if __name__ == "__main__":
    g = DirectedGraph()
    g.load_from_files(
        "data/processed/locations.json",
        "data/processed/existing_roads.json",
        "data/processed/landmarks.json",
    )
    print("Vertices:", g.V)
    print("Edges:", g.E)
    print("Landmarks:", len(g.landmarks))
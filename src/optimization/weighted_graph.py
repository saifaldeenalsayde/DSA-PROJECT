import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.stack_queue import Node
class Bag:
    def __init__(self):
        self.first = None
        self.n = 0
    def is_empty(self):
        return self.first is None
    def size(self):
        return self.n
    def add(self, item):
        old_first = self.first
        self.first = Node(item, old_first)
        self.n += 1
    def __iter__(self):
        curr = self.first
        while curr is not None:
            yield curr.item
            curr = curr.next
class Edge:
    def __init__(self, v, w, weight):
        self.v = v
        self.w = w
        self.weight = weight
    def either(self):
        return self.v
    def other(self, vertex):
        if vertex == self.v:
            return self.w
        return self.v
    def compare_to(self, that):
        if self.weight < that.weight:
            return -1
        elif self.weight > that.weight:
            return 1
        return 0
    def __lt__(self, other):
        return self.compare_to(other) < 0
    def __gt__(self, other):
        return self.compare_to(other) > 0
class EdgeWeightedGraph:
    def __init__(self, V):
        self._V = V
        self._E = 0
        self._adj = [Bag() for i in range(V)]
    def V(self):
        return self._V
    def E(self):
        return self._E
    def add_edge(self, e):
        v = e.either()
        w = e.other(v)
        self._adj[v].add(e)
        self._adj[w].add(e)
        self._E += 1
    def adj(self, v):
        return self._adj[v]
    def edges(self):
        b = Bag()
        for v in range(self._V):
            for e in self._adj[v]:
                if e.other(v) > v:
                    b.add(e)
        return b

def build_stops_graph(stops, get_distance):
    speed_mps=10.0
    n = len(stops)
    graph = EdgeWeightedGraph(n)
    for i in range(n):
        for j in range(i + 1, n):
            node_i = stops[i]["node_id"]
            node_j = stops[j]["node_id"]
            dist_ij = get_distance(node_i, node_j)
            dist_ji = get_distance(node_j, node_i)
            if dist_ij == float("inf") or dist_ji == float("inf"):
                continue
            time_ij = dist_ij / speed_mps
            time_ji = dist_ji / speed_mps
            avg_time = (time_ij + time_ji) / 2.0
            graph.add_edge(Edge(i, j, avg_time))
    return graph
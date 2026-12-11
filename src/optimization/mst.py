import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.stack_queue import Stack, Queue
from src.core.priority_queue import MinPQ
from src.core.sorting import merge_sort
from src.optimization.weighted_graph import Bag
class LazyPrimMST:
    def __init__(self, graph):
        self.pq = MinPQ()
        self.mst_edges = Queue()
        self.mst_count = 0
        self.total_weight = 0.0
        self.marked = [False] * graph.V()
        if graph.V() > 0:
            self.visit(graph, 0)
        while not self.pq.is_empty() and self.mst_count < graph.V() - 1:
            e = self.pq.del_min()
            v = e.either()
            w = e.other(v)
            if self.marked[v] and self.marked[w]:
                continue
            self.mst_edges.enqueue(e)
            self.mst_count += 1
            self.total_weight += e.weight
            if not self.marked[v]:
                self.visit(graph, v)
            if not self.marked[w]:
                self.visit(graph, w)
    def visit(self, graph, v):
        self.marked[v] = True
        for e in graph.adj(v):
            if not self.marked[e.other(v)]:
                self.pq.insert(e)
    def edges(self):
        edges_list = []
        curr = self.mst_edges.first
        while curr is not None:
            edges_list.append(curr.item)
            curr = curr.next
        return edges_list
    def weight(self):
        return self.total_weight

def mst_visit_order(mst_edges, V, start=0):
    if V == 0:
        return []
    tree = [Bag() for i in range(V)]
    for edge in mst_edges:
        v = edge.either()
        w = edge.other(v)
        tree[v].add((edge.weight, w))
        tree[w].add((edge.weight, v))
    visited = [False] * V
    order = []
    stack = Stack()
    stack.push(start)
    while not stack.is_empty():
        current = stack.pop()
        if visited[current]:
            continue
        visited[current] = True
        order.append(current)
        neighbors = [item for item in tree[current]]
        sorted_neighbors = merge_sort(neighbors)
        if sorted_neighbors is not None:
            neighbors = sorted_neighbors
        for i in range(len(neighbors) - 1, -1, -1):
            next_node = neighbors[i][1]
            if not visited[next_node]:
                stack.push(next_node)
    return order
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.stack_queue import Queue, Stack

class DFSPaths:
    def __init__(self, graph, start):
        self.start = start
        self.marked = {}
        self.edge_to = {}
        self.visit_order = []
        self.dfs(graph, start)
    def dfs(self, graph, start):
        stack = Stack()
        stack.push(start)
        while not stack.is_empty():
            v = stack.pop()
            if self.marked.get(v, False):
                continue
            self.marked[v] = True
            self.visit_order.append(v)
            neighbors = [edge.to_vertex() for edge in graph.get_neighbors(v)]
            for w in reversed(neighbors):
                if not self.marked.get(w, False):
                    if w not in self.edge_to:
                        self.edge_to[w] = v
                    stack.push(w)
    def has_path_to(self, v):
        return self.marked.get(v, False)
    def path_to(self, v):
        if not self.has_path_to(v):
            return None
        path_stack = Stack()
        curr = v
        while curr != self.start:
            path_stack.push(curr)
            curr = self.edge_to[curr]
        path_stack.push(self.start)
        path = []
        while not path_stack.is_empty():
            path.append(path_stack.pop())
        return path

class BFSPaths:
    def __init__(self, graph, start):
        self.start = start
        self.marked = {}
        self.edge_to = {}
        self.dist_to = {}
        self.visit_order = []
        self.bfs(graph, start)
    def bfs(self, graph, start):
        queue = Queue()
        self.marked[start] = True
        self.dist_to[start] = 0
        queue.enqueue(start)
        while not queue.is_empty():
            v = queue.dequeue()
            self.visit_order.append(v)
            for edge in graph.get_neighbors(v):
                w = edge.to_vertex()
                if not self.marked.get(w, False):
                    self.marked[w] = True
                    self.edge_to[w] = v
                    self.dist_to[w] = self.dist_to[v] + 1
                    queue.enqueue(w)
    def has_path_to(self, v):
        return self.marked.get(v, False)
    def path_to(self, v):
        if not self.has_path_to(v):
            return None
        path_stack = Stack()
        curr = v
        while curr != self.start:
            path_stack.push(curr)
            curr = self.edge_to[curr]
        path_stack.push(self.start)
        path = []
        while not path_stack.is_empty():
            path.append(path_stack.pop())
        return path
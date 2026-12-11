import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.stack_queue import Stack
from src.core.priority_queue import MinPQ

class DijkstraPaths:
    def __init__(self, graph, start_node):
        self.start_node = start_node
        self.dist_to = {start_node: 0.0}
        self.edge_to = {}
        self.marked = {}
        self.run_dijkstra(graph)
    def run_dijkstra(self, graph):
        priority_queue = MinPQ()
        priority_queue.insert((0.0, self.start_node))
        while not priority_queue.is_empty():
            current_distance, current_node = priority_queue.del_min()
            if self.marked.get(current_node, False):
                continue
            self.marked[current_node] = True
            for edge in graph.get_neighbors(current_node):
                self.relax(edge, priority_queue)
    def relax(self, edge, priority_queue):
        source_node = edge.from_vertex()
        target_node = edge.to_vertex()
        new_distance = self.dist_to[source_node] + edge.weight
        if new_distance < self.dist_to.get(target_node, float("inf")):
            self.dist_to[target_node] = new_distance
            self.edge_to[target_node] = edge
            priority_queue.insert((new_distance, target_node))
    def has_path_to(self, target_node):
        return target_node in self.dist_to
    def path_to(self, target_node):
        if not self.has_path_to(target_node):
            return []
        path_stack = Stack()
        current_node = target_node
        while current_node != self.start_node:
            path_stack.push(current_node)
            current_node = self.edge_to[current_node].from_vertex()
        path_stack.push(self.start_node)
        path = []
        while not path_stack.is_empty():
            path.append(path_stack.pop())
        return path
    def edges_to(self, target_node):
        if not self.has_path_to(target_node):
            return []
        edge_stack = Stack()
        current_node = target_node
        while current_node != self.start_node:
            edge = self.edge_to[current_node]
            edge_stack.push(edge)
            current_node = edge.from_vertex()
        edges = []
        while not edge_stack.is_empty():
            edges.append(edge_stack.pop())
        return edges

def route_delivery_stops(graph, start_stop, route_stops):
    current_node = start_stop["node_id"]
    full_path = [current_node]
    all_edges = []
    legs = []
    total_cost = 0.0
    reachable = True
    for stop in route_stops:
        next_node = stop["node_id"]
        if next_node == current_node:
            segment_path = [current_node]
            segment_edges = []
            segment_cost = 0.0
        else:
            shortest_paths = DijkstraPaths(graph, current_node)
            segment_path = shortest_paths.path_to(next_node)
            segment_edges = shortest_paths.edges_to(next_node)
            segment_cost = shortest_paths.dist_to.get(next_node, float("inf"))
        legs.append({
            "order_id": stop.get("order_id"),
            "from_node": current_node,
            "to_node": next_node,
            "target": stop.get("target"),
            "path": segment_path,
            "edges": segment_edges,
            "cost": segment_cost,
        })
        if segment_path:
            full_path.extend(segment_path[1:])
            all_edges.extend(segment_edges)
            total_cost += segment_cost
        else:
            reachable = False
            total_cost = float("inf")
        current_node = next_node
    return {
        "full_path": full_path,
        "edges": all_edges,
        "legs": legs,
        "total_cost": total_cost,
        "reachable": reachable,
    }
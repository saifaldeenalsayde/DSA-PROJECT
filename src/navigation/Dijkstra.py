import heapq


class DijkstraPaths:
    def __init__(self, graph, start, weight_key="weight"):
        self.graph = graph
        self.start = start
        self.weight_key = weight_key
        self.dist_to = {start: 0.0}
        self.prev_node = {}
        self.edge_to = {}
        self._run()

    def _get_to(self, edge):
        if isinstance(edge, dict):
            if "w" in edge:
                return edge["w"]
            if "to" in edge:
                return edge["to"]
            if "target" in edge:
                return edge["target"]
            return None

        if hasattr(edge, "w"):
            return edge.w
        if hasattr(edge, "to"):
            return edge.to
        if hasattr(edge, "target"):
            return edge.target
        return None

    def _get_weight(self, edge):
        if isinstance(edge, dict):
            if self.weight_key in edge and edge[self.weight_key] is not None:
                return float(edge[self.weight_key])
            if "weight" in edge and edge["weight"] is not None:
                return float(edge["weight"])
            return 1.0

        if hasattr(edge, self.weight_key):
            val = getattr(edge, self.weight_key)
            if val is not None:
                return float(val)
        if hasattr(edge, "weight") and edge.weight is not None:
            return float(edge.weight)
        return 1.0

    def _run(self):
        pq = [(0.0, self.start)]
        visited = set()

        while pq:
            curr_dist, u = heapq.heappop(pq)
            if u in visited:
                continue
            visited.add(u)

            for edge in self.graph.get_neighbors(u):
                v = self._get_to(edge)
                if v is None or v in visited:
                    continue

                w = self._get_weight(edge)
                new_dist = curr_dist + w

                if new_dist < self.dist_to.get(v, float("inf")):
                    self.dist_to[v] = new_dist
                    self.prev_node[v] = u
                    self.edge_to[v] = edge
                    heapq.heappush(pq, (new_dist, v))

    def has_path_to(self, target):
        return target in self.dist_to

    def path_to(self, target):
        if not self.has_path_to(target):
            return []

        path = []
        curr = target
        while curr != self.start:
            if curr not in self.prev_node:
                return []
            path.append(curr)
            curr = self.prev_node[curr]
        path.append(self.start)
        path.reverse()
        return path

    def edges_to(self, target):
        if not self.has_path_to(target):
            return []

        edges = []
        curr = target
        while curr != self.start:
            if curr not in self.edge_to or curr not in self.prev_node:
                return []
            edges.append(self.edge_to[curr])
            curr = self.prev_node[curr]
        edges.reverse()
        return edges


def route_delivery_stops(graph, start_stop, route_stops, weight_key="weight"):
    curr_node = start_stop["node_id"]
    full_path = [curr_node]
    all_edges = []
    legs = []
    total_cost = 0.0

    for stop in route_stops:
        next_node = stop["node_id"]
        sp = DijkstraPaths(graph, curr_node, weight_key=weight_key)
        seg_path = sp.path_to(next_node)
        seg_edges = sp.edges_to(next_node)
        seg_cost = sp.dist_to.get(next_node, float("inf"))

        legs.append({
            "order_id": stop.get("order_id"),
            "from_node": curr_node,
            "to_node": next_node,
            "path": seg_path,
            "edges": seg_edges,
            "cost": seg_cost,
        })

        if seg_path:
            full_path.extend(seg_path[1:])
            all_edges.extend(seg_edges)
            total_cost += seg_cost

        curr_node = next_node

    return {
        "full_path": full_path,
        "edges": all_edges,
        "legs": legs,
        "total_cost": total_cost,
    }
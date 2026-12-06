from src.navigation.directed_graph import DirectedGraph
from src.navigation.traversals import BFSPaths, DFSPaths
from src.graph import load_geojson_graph, load_landmarks, plot_graph

g = DirectedGraph()
g.load_from_files(
    "data/processed/locations.json",
    "data/processed/existing_roads.json",
    "data/processed/landmarks.json",
)

start = 33
target = 40

bfs = BFSPaths(g, start)
dfs = DFSPaths(g, start)
bfs_path = bfs.path_to(target)

print("BFS count:", len(bfs.visit_order))
print("DFS count:", len(dfs.visit_order))
print("Has path (BFS):", bfs.has_path_to(target))
print("Dist (hops):", bfs.dist_to.get(target))
print("Path (BFS):", bfs_path)

if bfs_path:
    print("\n--- Path Edges Check ---")
    for i in range(len(bfs_path) - 1):
        u, v = bfs_path[i], bfs_path[i + 1]
        matched_edges = [e for e in g.get_neighbors(u) if e.get("to") == v]

        if matched_edges:
            for e in matched_edges:
                road_name = e.get("road_name") or e.get("name") or "N/A"
                print(
                    f"{u} -> {v} | Road: {road_name} | "
                    f"Weight: {e.get('weight', 'N/A')} | Oneway: {e.get('oneway', 'N/A')}"
                )
        else:
            print(f"{u} -> {v} | WARNING: No direct edge in graph!")
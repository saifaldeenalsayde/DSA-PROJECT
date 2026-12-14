# City Navigator & Delivery Planner

**Smart City Navigation, Multi-Stop Delivery Planning & Network Optimization**

---

## 1. Project Overview

**City Navigator & Delivery Planner** is a Python-based smart delivery planning and navigation application designed for delivery drivers operating within an urban area, modeled on New Cairo (Fifth Settlement / Tagamoa).

Instead of manually deciding which order to deliver next or calculating routes one by one, a dispatcher selects a dynamic batch of delivery orders (1 to 16 orders) starting from and returning to the central hub (**Gad Restaurant - Fifth Settlement**). The system organizes stops by priority, minimizes travel distance and time across equal-priority stops using a hybrid **MST + Linear Programming** pipeline, and computes street-by-street routes across the road network—enhanced with newly added **candidate routes** that shorten detours and reduce overall delivery distance and travel time.

### End-to-End System Workflow

1. **Order Management, Data Indexing & Candidate Routes (Role 3):** Manages the delivery order dataset (`orders.json`), powers fast record indexing and lookup via a custom Hash Table, ordered Symbol Table (`BinarySearchST`), and Binary Search Tree (BST), handles order status lifecycles and file persistence (`OrderManager`), and adds strategic candidate routes to the road network to optimize delivery distance and travel time.
2. **Dynamic Batch Loading, Priority Optimization & UI (Role 2):** Handles dynamic pending-batch loading (1–16 orders) through the unified Streamlit & Leaflet/MapLibre dashboard (`app.py`), sorts each delivery batch from highest to lowest priority using Mergesort and a Binary Min Heap (`MinPQ`), and optimizes equal-priority stops by building an Undirected Weighted Graph and running **Lazy Prim's MST**. For groups of size $k \le 5$, a custom **Mixed-Integer Linear Programming (MILP)** solver (Two-Phase Simplex + Branch-and-Bound) verifies and refines the sequence to guarantee global optimality; for larger groups ($k > 5$), the system automatically falls back to Lazy Prim's MST approximation to maintain real-time responsiveness.
3. **City Map Datasets & Street-by-Street Routing (Role 1):** Prepares and maps intersections, roads, and landmarks (`locations.json`, `existing_roads.json`, `landmarks.json` with nearest-intersection snapping), uses BFS/DFS and Connected Components to verify reachability, and runs Dijkstra's algorithm on a Directed Weighted Graph to compute the shortest/fastest path between consecutive stops while respecting one-way street directions.

---

## 2. Project Objectives

- Model a real urban road network using directed and undirected weighted graphs with distance and travel-time weights.
- Add candidate routes to the urban road network to improve connectivity and optimize delivery distance and travel time.
- Manage, search, and prioritize dynamic multi-stop delivery batches (1–16 orders) within a single driver shift.
- Combine priority-based ordering with a hybrid **Lazy Prim's MST + Linear Programming (Branch-and-Bound)** strategy to balance route optimality and real-time execution speed.
- Compute accurate street-by-street routes between consecutive stops while respecting one-way street constraints.
- Implement core sorting, searching, graph, and optimization data structures and algorithms from scratch in Python.
- Evaluate algorithm scaling and runtime behavior using **doubling-ratio benchmarking**.

---

## 3. Main Features

| Feature | Description |
| :--- | :--- |
| **Interactive City Map & Live Dispatch** | Displays Tagamoa intersections, landmarks, customer homes, one-way streets, and candidate routes on an interactive Leaflet/MapLibre map with real-time turn-by-turn vehicle simulation and Light/Dark themes. |
| **Landmark Route Finder** | Verifies reachability and computes shortest paths from the hub to any city landmark using Dijkstra's algorithm. |
| **Dynamic Batch Controls & Order Ledger** | Supports dynamic batch sizes (1–16 orders), BST/Symbol-Table-indexed order lookup and sorting (`BinarySearchST`), order creation, cancellation, and persistent status tracking (`pending`, `in progress`, `delivered`). |
| **Hybrid Delivery Optimizer (MST + MILP)** | Sequences equal-priority stops using Lazy Prim's MST and guarantees exact optimal routes for groups of up to 5 stops via custom Two-Phase Simplex + Branch-and-Bound, falling back to MST for larger groups ($k > 5$). |
| **Candidate Routes Optimization** | Adds new strategic candidate routes to the Fifth Settlement road network to eliminate long detours and reduce total delivery distance and travel time. |
| **Doubling-Ratio Benchmarking** | Evaluates algorithm scaling and runtime performance using the doubling-ratio method. |

---

## 4. Data Structures & Algorithms

All core data structures, graph algorithms, and optimization solvers are implemented from scratch in Python:

| Topic | Actual Application |
| :--- | :--- |
| **Stacks & Queues** | Path reconstruction in Dijkstra/BFS, MST traversal ordering, and delivery queues |
| **Elementary Sorting & Mergesort** | Insertion Sort and Mergesort for sorting delivery orders by priority |
| **Priority Queues & Heaps** | Binary Min Heap (`MinPQ`) for order prioritization, Dijkstra's algorithm, and Lazy Prim's MST |
| **Symbol Tables & BST** | `BinarySearchST` and Binary Search Tree (BST) for indexing, searching, sorting, and updating delivery records |
| **Hash Tables** | `O(1)` average-time lookup of landmarks, cached shortest paths, and active order records |
| **Directed Graphs** | Modeling the road network with one-way street directions and added candidate routes |
| **Undirected Weighted Graphs** | Modeling bidirectional travel-time connections across equal-priority delivery stops |
| **DFS & BFS** | Graph traversal, reachability verification, and MST tour ordering |
| **Connected Components** | Analyzing road network connectivity and verifying reachability across the graph |
| **Shortest Paths** | Dijkstra's algorithm for street-by-street routing between consecutive stops and landmarks |
| **Minimum Spanning Trees** | **Lazy Prim's MST** algorithm for minimum-time equal-priority stop sequencing and large-batch fallback ($k > 5$) |
| **Linear Programming (MILP)** | Custom **Two-Phase Simplex + Branch-and-Bound** solver guaranteeing globally optimal stop order for priority groups ($k \le 5$) |
| **Algorithm Analysis** | Theoretical complexity analysis and **doubling-ratio** benchmarking experiments |

---

## 5. Technology Stack

- **Language:** Python
- **Data Storage:** JSON (`locations.json`, `existing_roads.json`, `landmarks.json`, `orders.json`)
- **User Interface & Mapping:** Streamlit, Leaflet, MapLibre GL
- **Visualization & Testing:** Matplotlib (graph verification and route animation testing)
- **Version Control:** Git & GitHub

> **Implementation Rule:** All required data structures, graph algorithms, and the Linear Programming solver are built from scratch without relying on built-in graph, heap, sorting, or LP libraries. External libraries are used strictly for UI rendering, map visualization, and application support.

---

## 6. Team Members & Responsibilities

Development was divided into three tracks with clear module ownership:

### Role 1 — Graph, Map Data & Navigation
**Assignee:** Saif Aldeen Al Sayde
- Prepare and manage the city intersection, road, and landmark datasets (`locations.json`, `existing_roads.json`, `landmarks.json`), including Haversine snapping of landmarks and customer homes to their nearest road intersections (`nearest_node_id`, `snap_distance_m`).
- Implement a Directed Graph using an Adjacency List with one-way street direction support.
- Implement Stack and Queue data structures from scratch.
- Implement BFS, DFS, and Connected Components for reachability and network connectivity verification.
- Implement Dijkstra's shortest-path algorithm for street-by-street routing between consecutive stops.
- Develop and test the **Route Finder** module.

### Role 2 — Delivery Network Optimization & UI
**Assignee:** Rania Raafat
- Build weighted stop-graph models using real road-network distances and travel-time weights.
- Implement an Undirected Weighted Graph using an Adjacency List.
- Implement a Priority Queue and Binary Min Heap (`MinPQ`).
- Implement Insertion Sort and Mergesort for priority-based batch ordering.
- Implement **Lazy Prim's MST** algorithm and traversal ordering to sequence equal-priority stops.
- Implement a custom **Linear Programming / MILP solver (Two-Phase Simplex + Branch-and-Bound)** and integrate the hybrid optimization strategy (exact MILP for $k \le 5$, MST fallback for $k > 5$).
- Design, build, and integrate the interactive **Streamlit & Leaflet/MapLibre UI (`app.py`)**, including dynamic pending-batch loading (1–16 orders), live dispatch navigation, landmark routing, Light/Dark themes, and the Order Ledger interface.

### Role 3 — Data Management, Order Operations & Candidate Routes
**Assignee:** Ziad Mohamad
- Prepare, structure, and maintain the delivery orders dataset (`orders.json`) covering order IDs, customer home destinations, priority levels, and delivery statuses.
- Implement a custom **Hash Table** (`HashTable`) from scratch to provide `O(1)` average-time lookups across active orders, landmark resolution, and shortest-path distance caching.
- Implement an ordered **Symbol Table** (`BinarySearchST`) from scratch for sorted key indexing, fast Order ID search, and structured order-ledger display.
- Implement a **Binary Search Tree (BST)** from scratch to organize, search, update, and remove delivery records efficiently.
- Build the **`OrderManager`** engine (`orders_management.py`) supporting order creation, cancellation, status lifecycle management (`pending` → `in progress` → `delivered`), batch delivery state transitions (`start_batch`, `deliver_next_order`), and JSON file persistence (`save_orders_file`).
- Design and integrate **candidate routes** into the Fifth Settlement road network to bypass one-way bottlenecks, shorten detours, and optimize overall delivery distance and travel time.

---

## 7. Implementation Timeline

| Milestone | Deadline | Deliverables |
| :--- | :--- | :--- |
| **M1 — Proposal & Project Setup** | Nov 29, 2026 | Project proposal, team roles, and repository setup |
| **M2 — Core Data Structures** | Dec 6, 2026 | Sorting, Priority Queue, Stack/Queue, Symbol Table, BST, and Hash Table |
| **M3 — Graph & Optimization Algorithms** | Dec 13, 2026 | Directed & Undirected Graphs, traversal, Lazy Prim's MST, Linear Programming (MILP), Dijkstra, and candidate routes |
| **Integration & Benchmarking** | Dec 14–18, 2026 | End-to-end pipeline integration, unified Streamlit/Leaflet UI, doubling-ratio benchmarking, and documentation |
| **Code Freeze** | Dec 19, 2026 | Final stable release |
| **Final Presentation** | Dec 20, 2026 | Live demonstration and project discussion |

---

## 8. Development Workflow

The team follows a structured Git branching model:

- `main`: Stable, presentation-ready branch.
- `develop`: Active integration branch.
- `feat/*`: Individual feature branches per module.
- Completed work is reviewed and merged into `develop` via Pull Requests, with each member committing through their own GitHub account.

---

## 9. UI & Integration

All independently tested modules are integrated into a unified Streamlit dashboard (`app.py`) combining an interactive Leaflet/MapLibre live dispatch map, dynamic batch controls (1–16 orders), landmark navigation, and a BST-powered Order Ledger for end-to-end demonstration.

---

## 10. Project Outcome

A deployed, interactive city navigation and delivery planning system demonstrating the practical integration of custom-built Data Structures and Algorithms across BST-indexed order management, candidate route optimization, hybrid priority-aware multi-stop optimization (Lazy Prim's MST + exact MILP), one-way-aware shortest-path routing with Dijkstra's algorithm, and doubling-ratio performance benchmarking.

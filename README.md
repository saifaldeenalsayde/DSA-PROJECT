# City Navigator & Delivery Planner

**Smart City Navigation, Multi-Stop Delivery Planning & Network Optimization**

---

## 1. Project Overview

**City Navigator & Delivery Planner** is a Python-based smart delivery planning and navigation application designed for delivery drivers operating within an urban area, modeled on New Cairo (Fifth Settlement / Tagamoa).

Instead of manually deciding which order to deliver next or calculating routes one by one, a driver enters a batch of delivery orders for a shift. The system organizes the stops by priority, minimizes total travel time across equal-priority stops, and computes street-by-street routes across the real road network.

### End-to-End System Workflow

1. **Order Management & Location Lookup (Role 3):** Translates restaurant and customer landmark names into map intersections (`nearest_node_id` and `snap_distance_m`) using Symbol Tables and Hash Tables, and manages active delivery records using BST and AVL Trees.
2. **Priority Ordering & Minimum-Time Stop Sequencing (Role 2):** Sorts the shift's delivery batch from highest to lowest priority using Mergesort and a Binary Min Heap (`MinPQ`). Whenever two or more orders share the same priority, the system models travel times as an Undirected Weighted Graph and runs Prim's and Kruskal's MST algorithms (anchored at the driver's current position) to sequence those stops with minimal travel time, outputting an ordered stop list (`Start → A → B → C`).
3. **Street-by-Street Routing (Role 1):** Uses BFS/DFS and Connected Components to verify reachability, then runs Dijkstra's algorithm on a Directed Weighted Graph to compute the fastest/shortest path between each pair of consecutive stops while respecting one-way streets.

---

## 2. Project Objectives

* Model a real urban road network using directed and undirected weighted graphs with distance and travel-time weights.
* Manage, look up, and prioritize multi-stop delivery batches within a single driver shift.
* Combine priority-based ordering with Minimum Spanning Trees (MST) to minimize travel time across equal-priority stops and analyze road network connectivity.
* Compute accurate street-by-street routes between consecutive stops while respecting one-way street constraints.
* Implement all required sorting, searching, and graph data structures and algorithms from scratch.
* Evaluate and compare algorithm performance using time complexity analysis and doubling-ratio experiments.

---

## 3. Main Features

| Feature | Description |
| :--- | :--- |
| **City Map** | Displays Tagamoa intersections, landmarks, and existing one-way streets. |
| **Route Finder** | Verifies reachability and computes shortest/fastest paths between intersections using Dijkstra's algorithm. |
| **Delivery Planner** | Looks up landmark addresses, manages delivery records, and organizes active shift orders by priority. |
| **Delivery Network Optimizer** | Orders equal-priority stops and models minimum-time connection networks using Prim's and Kruskal's MST algorithms to reduce total shift travel time. |
| **Algorithm Lab** | Runs empirical benchmarks (sorting and MST comparisons) and visualizes performance results. |

---

## 4. Data Structures & Algorithms

All core course concepts are implemented from scratch in Python:

| Topic | Planned Application |
| :--- | :--- |
| **Stacks & Queues** | Path reconstruction in Dijkstra/BFS, MST traversal ordering, and order queues |
| **Elementary Sorting** | Insertion Sort (standalone benchmarking and small-subarray sorting) |
| **Mergesort** | Sorting delivery orders by priority and sorting graph edges by weight |
| **Priority Queues & Heaps** | Binary Min Heap (`MinPQ`) for order prioritization, Dijkstra's algorithm, and Prim's MST |
| **Symbol Tables** | Key-value mapping of landmark and customer names to intersection node IDs |
| **BST & Balanced Search Trees** | Organizing, updating, and searching delivery records using BST and AVL Trees |
| **Hash Tables** | `O(1)` average-time lookup of active orders and city locations |
| **Directed Graphs** | Modeling the existing road network with one-way street directions |
| **Undirected Graphs** | Modeling bidirectional travel-time connections across roads and delivery stops |
| **DFS & BFS** | Graph traversal, reachability verification, and MST tour ordering |
| **Connected Components** | Analyzing road network connectivity and detecting isolated subgraphs |
| **Shortest Paths** | Dijkstra's algorithm for street-by-street routing between consecutive stops |
| **Minimum Spanning Trees & Union-Find** | Prim's and Kruskal's algorithms (with Disjoint Set Union) for minimum-time delivery networks |
| **Algorithm Analysis** | Theoretical complexity analysis and empirical doubling-ratio experiments |

> **Optional Extension:** Linear Programming for delivery scheduling optimization, depending on team progress and implementation feasibility.

---

## 5. Technology Stack

* **Language:** Python
* **Data Storage:** JSON (`locations.json`, `existing_roads.json`, `landmarks.json`, `delivery_orders.json`)
* **User Interface:** Streamlit
* **Visualization:** Matplotlib
* **Version Control:** Git & GitHub

> **Implementation Rule:** All required data structures and algorithms are built from scratch without relying on built-in graph, heap, or sorting implementations. External libraries are used strictly for UI rendering, visualization, and general application support.

---

## 6. Team Members & Responsibilities

Development is divided into three parallel tracks with clear module ownership:

### Role 1 — Graph & Navigation
**Assignee:** Saif Aldeen Al Sayde
* Prepare and manage city intersection and existing-road datasets (`locations.json`, `existing_roads.json`).
* Implement a Directed Graph using an Adjacency List.
* Implement Stack and Queue from scratch.
* Implement BFS, DFS, and Connected Components for reachability and connectivity analysis.
* Implement Dijkstra's shortest-path algorithm for street-by-street routing between consecutive stops.
* Develop and test the **Route Finder** module.

### Role 2 — Delivery Network Optimization & Algorithm Analysis
**Assignee:** Rania Raafat
* Derive travel-time weights on the existing road network and prepare optimization datasets across delivery stops.
* Implement an Undirected Weighted Graph using a Linked List-based Adjacency List and Union-Find (Disjoint Set).
* Implement a Priority Queue and Binary Min Heap (`MinPQ`).
* Implement Insertion Sort and Mergesort.
* Implement Prim's and Kruskal's MST algorithms to sequence equal-priority stops and construct minimum-time connection networks.
* Conduct doubling-ratio performance experiments and visualize sorting and MST benchmarks.
* Explore Linear Programming as an optional extension.

### Role 3 — Data Management & Delivery Planning
**Assignee:** Ziad Mohamad
* Prepare and manage landmark and delivery-order datasets (`landmarks.json`, `delivery_orders.json`).
* Implement Symbol Table and Hash Table for fast location and order lookup.
* Implement Binary Search Tree (BST) and AVL Tree for organizing delivery records.
* Develop delivery-order management and prioritization operations.
* Integrate data management structures with the optimization and routing pipeline to build the **Delivery Planner** module.

---

## 7. Implementation Timeline

| Milestone | Deadline | Deliverables |
| :--- | :--- | :--- |
| **M1 — Proposal & Project Setup** | Nov 29, 2026 | Project proposal, team roles, and repository setup |
| **M2 — Core Data Structures** | Dec 6, 2026 | Sorting, Priority Queue, Stack/Queue, Symbol Table, and Hash Table |
| **M3 — Graph Algorithms** | Dec 13, 2026 | Directed & Undirected Graphs, traversal, MST, and shortest paths |
| **Integration & Testing** | Dec 14–18, 2026 | End-to-end pipeline integration, unified Streamlit UI, testing, and documentation |
| **Code Freeze** | Dec 19, 2026 | Final stable release |
| **Final Presentation** | Dec 20, 2026 | Live demonstration and project discussion |

---

## 8. Development Workflow

The team follows a structured Git branching model:

* `main`: Stable, presentation-ready branch.
* `develop`: Active integration branch.
* `feat/*`: Individual feature branches per module.
* All completed work is reviewed and merged into `develop` via Pull Requests, with each member committing through their own GitHub account.

---

## 9. UI & Integration

Each team member builds and tests a modular Streamlit component independently for their assigned role. Once verified, all modules are integrated into a single unified Streamlit dashboard (`app.py`) for end-to-end testing and live demonstration.

---

## 10. Expected Outcome

A functional, interactive city navigation and delivery planning system that demonstrates the practical integration of custom-built Data Structures and Algorithms across order management, priority-aware multi-stop MST optimization, and one-way-aware shortest-path routing.

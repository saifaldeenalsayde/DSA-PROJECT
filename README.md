# City Navigator & Delivery Planner
Smart City Navigation, Multi-Stop Delivery Planning & Network Optimization

## 1. Project Overview
**City Navigator & Delivery Planner** is a Python-based smart delivery planning and navigation application designed for delivery drivers operating within a city area, such as New Cairo (Tagamoa).

Instead of manually deciding which order to deliver next or calculating every route separately, a driver enters a batch of delivery orders in a single session, and the application generates an organized, time-efficient delivery plan across the existing road network.

### End-to-End System Workflow
1. **Order Lookup & Prioritization (Role 3):** Translates restaurant and customer names into map intersections using Symbol/Hash Tables and organizes orders by priority using BST/AVL Trees and Sorting.
2. **Minimum-Time Connection Network (Role 2):** Models travel times across delivery locations and existing roads as an Undirected Weighted Graph, using **Prim's and Kruskal's MST algorithms** to build a minimum-time connection tree (enabling en-route deliveries and clustering nearby stops without constructing new physical roads).
3. **Street-by-Street Routing (Role 1):** Uses **BFS/DFS** for reachability checks and **Dijkstra's algorithm** on a Directed Graph to compute the fastest/shortest path between consecutive stops while respecting one-way streets.

---

## 2. Project Objectives
- Model an existing urban road network using directed and undirected weighted graphs (with distance and travel-time weights).
- Manage, look up, and prioritize multiple delivery orders in a single driver shift.
- Build minimum-time connection networks (MST) across delivery stops and road intersections to minimize total travel time.
- Find the fastest street-by-street routes between locations while respecting one-way streets.
- Implement and compare sorting, searching, and graph algorithms from scratch.
- Analyze algorithm performance using time complexity and doubling-ratio experiments.

---

## 3. Main Features

| Feature | Description |
| :--- | :--- |
| **City Map** | Display Tagamoa intersections, landmarks, and existing one-way roads. |
| **Route Finder** | Verify reachability and find shortest/fastest paths between locations using Dijkstra's algorithm. |
| **Delivery Planner** | Look up addresses, organize records, and prioritize multiple delivery orders. |
| **Delivery Network Optimizer** | Build a minimum-time MST connection network across delivery locations and road intersections to reduce total shift time. |
| **Algorithm Lab** | Compare sorting algorithms and visualize performance results. |

---

## 4. Data Structures & Algorithms
The project implements the following course concepts from scratch:

| Topic | Planned Application |
| :--- | :--- |
| **Stacks & Queues** | Path reconstruction in Dijkstra/BFS, order queues, and graph traversals |
| **Elementary Sorting** | Bubble, Selection, and Insertion Sort for order and benchmark comparisons |
| **Mergesort** | Efficient sorting of delivery records and graph edges |
| **Priority Queues & Heaps** | Binary Min Heap (`MinPQ`) for order prioritization, Dijkstra, and MST |
| **Symbol Tables** | Key-value mapping of landmark/customer names to map node IDs |
| **BST & Balanced Search Trees** | Organizing and searching delivery records using BST and AVL Trees |
| **Hash Tables** | Fast $O(1)$ average-time lookup of locations and active orders |
| **Directed Graphs** | Representing existing roads with one-way street directions |
| **Undirected Graphs** | Modeling bidirectional travel-time connections across existing roads and delivery stops |
| **DFS & BFS** | Graph traversal, reachability verification, and MST tour ordering |
| **Connected Components** | Analyzing road network connectivity and isolated subgraphs |
| **Shortest Paths** | Dijkstra's Algorithm for street-by-street routing between stops |
| **Minimum Spanning Trees** | Prim's and Kruskal's Algorithms for minimum-time delivery connection networks |
| **Algorithm Analysis** | Time complexity analysis and doubling-ratio experiments |

> **Optional Extension:** Linear Programming for delivery scheduling optimization, depending on the team's progress and implementation feasibility.

---

## 5. Technology Stack
- **Language:** Python
- **Data Storage:** JSON (`locations.json`, `existing_roads.json`, `landmarks.json`, `delivery_orders.json`)
- **UI:** Streamlit
- **Visualization:** Matplotlib
- **Version Control:** Git & GitHub

> **Implementation Rule:** All required data structures and algorithms are implemented from scratch. External libraries are used only for UI, visualization, and general application support.

---

## 6. Team Members & Responsibilities
The work is divided into three main roles to enable parallel development and clear task ownership:

### Role 1 — Graph & Navigation
**Assignee:** Saif Aldeen Al Sayde
- Prepare and manage city intersections and existing-road JSON data (`locations.json`, `existing_roads.json`).
- Implement Directed Graph using an Adjacency List.
- Implement Stack and Queue from scratch.
- Implement BFS, DFS, and graph connectivity analysis (Connected Components).
- Implement Dijkstra's shortest-path algorithm for street-by-street routing between stops.
- Develop and test the **Route Finder** component.

### Role 2 — Delivery Network Optimization & Algorithm Analysis
**Assignee:** Rania Raafat
- Derive travel-time weights on the existing road network and prepare optimization datasets across delivery stops.
- Implement an Undirected Weighted Graph using an Adjacency List and Union-Find (Disjoint Set).
- Implement Priority Queue and Binary Min Heap (`MinPQ`).
- Implement Prim's and Kruskal's MST algorithms to construct minimum-time connection networks across delivery locations.
- Implement Bubble Sort, Selection Sort, Insertion Sort, and Mergesort.
- Conduct performance experiments using doubling ratios and visualize MST & sorting benchmarks.
- Explore Linear Programming as an optional extension.

### Role 3 — Data Management & Delivery Planning
**Assignee:** Ziad Mohamad
- Prepare and manage landmarks and delivery-order JSON data (`landmarks.json`, `delivery_orders.json`).
- Implement Hash Table and Symbol Table for fast location and order lookup.
- Implement Binary Search Tree (BST) and AVL Tree for organizing delivery records.
- Develop delivery-order management and prioritization operations.
- Integrate data structures with the optimization and routing pipeline to develop the **Delivery Planner** component.

---

## 7. Implementation Timeline

| Milestone | Deadline | Deliverables |
| :--- | :--- | :--- |
| **M1 — Proposal & Project Setup** | Nov 29, 2026 | Project proposal, team roles, and repository setup |
| **M2 — Core Data Structures** | Dec 6, 2026 | Sorting, Priority Queue, Stack/Queue, Symbol Table, and Hash Table |
| **M3 — Graph Algorithms** | Dec 13, 2026 | Directed & Undirected Graphs, traversal, MST, and shortest paths |
| **Integration & Testing** | Dec 14–18, 2026 | Component integration, main Streamlit UI, testing, and documentation |
| **Code Freeze** | Dec 19, 2026 | Final stable version |
| **Final Presentation** | Dec 20, 2026 | Live demonstration and project discussion |

---

## 8. Development Workflow
The team follows a Git-based workflow:
- **`main`**: Stable project version.
- **`develop`**: Main integration branch.
- **`feat/*`**: Individual feature branches.
- Pull Requests are used to review and merge completed work into `develop`.
- Each member contributes through their own GitHub account.

---

## 9. UI & Deployment
Each member develops a modular Streamlit tab/component to test and demonstrate their assigned functionality independently. Once the components are ready, the team integrates them into one unified Streamlit application (`app.py`) for final testing and live demonstration.

---

## 10. Expected Outcome
A functional and interactive city navigation and delivery planning application that demonstrates the practical integration of Data Structures and Algorithms in order management, minimum-time multi-stop network optimization, and one-way-aware shortest-path routing.

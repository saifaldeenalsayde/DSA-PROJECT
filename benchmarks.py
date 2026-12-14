import json
import math
import sys
import time
from pathlib import Path
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.navigation.Dijkstra import route_delivery_stops
from src.navigation.directed_graph import DirectedGraph
from src.optimization.delivery_optimizer import (
    make_distance_fn,
    plan_delivery_order,
)


def build_scaled_batch(base_orders, target_n):
    if not base_orders:
        return []
    scaled = []
    for i in range(target_n):
        src = base_orders[i % len(base_orders)]
        scaled.append({
            "order_id": f"{src.get('order_id', i)}_{i}",
            "name": src.get("name"),
            "priority": src.get("priority", 1),
            "status": "pending",
        })
    return scaled


def measure_warm_pipeline_ms(g, get_distance, batch_list, landmarks_path, speed_mps=10.0):

    t0 = time.perf_counter()
    plan = plan_delivery_order(
        batch_list,
        get_distance,
        landmarks_path=str(landmarks_path),
        speed_mps=speed_mps,
        return_to_start=False,
    )
    start_stop = plan.get("start_stop") if isinstance(plan, dict) else None
    route_stops = plan.get("route_stops", []) if isinstance(plan, dict) else []
    route_delivery_stops(g, start_stop, route_stops)
    return (time.perf_counter() - t0) * 1000.0


def fit_power_law_loglog(ns, times_ms):
        
    xs = [math.log2(n) for n in ns]
    ys = [math.log2(t) for t in times_ms]
    k = len(xs)
    mean_x = sum(xs) / k
    mean_y = sum(ys) / k

    num = sum((xs[i] - mean_x) * (ys[i] - mean_y) for i in range(k))
    den = sum((xs[i] - mean_x) ** 2 for i in range(k))
    b = num / den if den != 0 else 0.0
    c = mean_y - b * mean_x
    a = 2 ** c
    return a, b, c


def run_empirical_analysis(
    locations_path=PROJECT_ROOT / "data" / "processed" / "locations.json",
    roads_path=PROJECT_ROOT / "data" / "processed" / "existing_roads.json",
    landmarks_path=PROJECT_ROOT / "data" / "processed" / "landmarks.json",
    orders_path=PROJECT_ROOT / "data" / "processed" / "orders.json",
    sizes=(2, 4, 8, 16, 32),
    trials_per_size=5,
):
    g0 = time.perf_counter()
    g = DirectedGraph()
    g.load_from_files(str(locations_path), str(roads_path), str(landmarks_path))
    get_distance = make_distance_fn(g)
    t_graph_ms = (time.perf_counter() - g0) * 1000.0
    print(f"Cold Graph Load Time: {t_graph_ms:.2f} ms\n")

    with open(orders_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    base_orders = raw_data if isinstance(raw_data, list) else raw_data.get("orders", [])

    warmup_batch = build_scaled_batch(base_orders, 2)
    measure_warm_pipeline_ms(g, get_distance, warmup_batch, landmarks_path)

    ns = []
    avg_times = []

    print("=== Empirical Analysis Table (Warm Start) ===")
    print(f"{'N':>6} | {'T(N) [ms]':>11} | {'Ratio':>8} | {'lg(Ratio)':>10}")
    print("-" * 44)

    prev_t = None
    last_lg_ratio = 0.0
    for n in sizes:
        batch = build_scaled_batch(base_orders, n)
        runs = [
            measure_warm_pipeline_ms(g, get_distance, batch, landmarks_path)
            for _ in range(trials_per_size)
        ]
        t_avg = sum(runs) / len(runs)
        ns.append(n)
        avg_times.append(t_avg)

        if prev_t is not None and prev_t > 0:
            ratio = t_avg / prev_t
            lg_ratio = math.log2(ratio)
            last_lg_ratio = lg_ratio
            print(f"{n:>6} | {t_avg:>11.3f} | {ratio:>8.2f} | {lg_ratio:>10.2f}")
        else:
            print(f"{n:>6} | {t_avg:>11.3f} | {'-':>8} | {'-':>10}")
        prev_t = t_avg

    a_reg, b_reg, c_reg = fit_power_law_loglog(ns, avg_times)

    
    b_dbl = last_lg_ratio
    a_dbl = avg_times[-1] / (ns[-1] ** b_dbl)

    print("\n=== Power-Law Running Time Formula: T(N) = a * N^b ===")
    print(f"[Log-Log Regression]  T(N) = {a_reg:.4e} * N^{b_reg:.3f}  ms")
    print(f"[Doubling Hypothesis] T(N) = {a_dbl:.4e} * N^{b_dbl:.3f}  ms")

    pred_64 = a_reg * (64 ** b_reg)
    print(f"Predicted T(64)            = {pred_64:.2f} ms")

 
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    ax1.plot(ns, avg_times, "o-", color="#dc2626", linewidth=2, label="Measured T(N)")
    smooth_n = [ns[0] + i * (ns[-1] - ns[0]) / 100 for i in range(101)]
    smooth_t = [a_reg * (x ** b_reg) for x in smooth_n]
    ax1.plot(
        smooth_n,
        smooth_t,
        "--",
        color="#1e3a8a",
        linewidth=1.5,
        label=f"Model: {a_reg:.2e} * N^{b_reg:.2f}",
    )
    ax1.set_title("Standard Plot: Running Time T(N) vs Input Size N")
    ax1.set_xlabel("Input Size N (Orders in Batch)")
    ax1.set_ylabel("Running Time T(N) [ms]")
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    ax2.loglog(ns, avg_times, "o-", base=2, color="#16a34a", linewidth=2, label="Empirical Data")
    ax2.loglog(
        smooth_n,
        smooth_t,
        "--",
        base=2,
        color="#1e3a8a",
        linewidth=1.5,
        label=f"Slope b = {b_reg:.2f}",
    )
    ax2.set_title("Log-Log Plot: lg(T(N)) vs lg(N)")
    ax2.set_xlabel("lg N (Orders in Batch, log2 scale)")
    ax2.set_ylabel("lg T(N) [ms, log2 scale]")
    ax2.grid(True, which="both", alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    run_empirical_analysis(sizes=(2, 4, 8, 16, 32), trials_per_size=5)
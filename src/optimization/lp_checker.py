import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.hash_table import HashTable

EPS = 1e-9

def calc_stops_time(stops, get_distance, speed_mps):
    if len(stops) <= 1:
        return 0.0
    total = 0.0
    for i in range(len(stops) - 1):
        d = get_distance(stops[i]["node_id"], stops[i + 1]["node_id"])
        if d is None or d == float("inf"):
            return float("inf")
        total += d
    return total / speed_mps

def pivot(table, BV, p_row, p_col):
    rows = len(table)
    cols = len(table[0])
    pv = table[p_row][p_col]
    for j in range(cols):
        table[p_row][j] /= pv
    for i in range(rows):
        if i == p_row:
            continue
        f = table[i][p_col]
        if abs(f) > EPS:
            for j in range(cols):
                table[i][j] -= f * table[p_row][j]
            if -EPS < table[i][cols - 1] < 0.0:
                table[i][cols - 1] = 0.0
    BV[p_row] = p_col

def simplex(table, BV):
    f = len(table) - 1
    sol = len(table[0]) - 1
    for i in range(5000):
        p_col = -1
        for j in range(sol):
            if table[f][j] < -EPS:
                p_col = j
                break
        if p_col == -1:
            return True
        p_row = -1
        min_r = float("inf")
        for i in range(f):
            val = table[i][p_col]
            if val > EPS:
                r = table[i][sol] / val
                if r < min_r - EPS:
                    min_r = r
                    p_row = i
                elif abs(r - min_r) <= EPS and (p_row == -1 or BV[i] < BV[p_row]):
                    p_row = i
        if p_row == -1:
            return False
        pivot(table, BV, p_row, p_col)
    return False

def two_phase(C, A_le, B_le, A_eq, B_eq):
    n = len(C)
    m_le = len(A_le)
    m_eq = len(A_eq)
    m = m_le + m_eq
    u_start = n + m_le
    sol = u_start + m_eq
    table = [[0.0] * (sol + 1) for _ in range(m + 1)]
    BV = []
    for i in range(m_le):
        for j in range(n):
            table[i][j] = A_le[i][j]
        table[i][n + i] = 1.0
        table[i][sol] = B_le[i]
        BV.append(n + i)
    for k in range(m_eq):
        i = m_le + k
        for j in range(n):
            table[i][j] = A_eq[k][j]
        table[i][u_start + k] = 1.0
        table[i][sol] = B_eq[k]
        BV.append(u_start + k)
    for k in range(m_eq):
        table[m][u_start + k] = 1.0
    for i in range(m_le, m):
        for j in range(sol + 1):
            table[m][j] -= table[i][j]
    if not simplex(table, BV):
        return None, None
    if -table[m][sol] > EPS:
        return None, None
    rows = []
    for i in range(m):
        if BV[i] >= u_start:
            p_col = -1
            for j in range(u_start):
                if abs(table[i][j]) > EPS:
                    p_col = j
                    break
            if p_col != -1:
                table[i][sol] = 0.0
                pivot(table, BV, i, p_col)
                rows.append(i)
        else:
            rows.append(i)
    sol2 = u_start
    table2 = []
    BV2 = []
    for i in rows:
        table2.append(table[i][:u_start] + [table[i][sol]])
        BV2.append(BV[i])
    f_row = [0.0] * (sol2 + 1)
    for j in range(n):
        f_row[j] = C[j]
    for i in range(len(rows)):
        bv = BV2[i]
        if bv < n and abs(C[bv]) > EPS:
            for j in range(sol2 + 1):
                f_row[j] -= C[bv] * table2[i][j]
    table2.append(f_row)
    if not simplex(table2, BV2):
        return None, None
    x = [0.0] * n
    for i in range(len(rows)):
        bv = BV2[i]
        if bv < n:
            val = table2[i][sol2]
            x[bv] = 0.0 if abs(val) < EPS else val
    return -table2[len(rows)][sol2], x

def lp_check_group(start_stop, group_stops, get_distance, speed_mps, mst_time):
    k = len(group_stops)
    if k <= 1 or k > 5:
        return None, mst_time
    stops = [start_stop] + group_stops
    x_idx = HashTable()
    C = []
    for i in range(k + 1):
        for j in range(1, k + 1):
            if i == j:
                continue
            d = get_distance(stops[i]["node_id"], stops[j]["node_id"])
            if d is None or d == float("inf"):
                continue
            x_idx.put((i, j), len(C))
            C.append(d / speed_mps)
    n = len(C)
    A_eq, B_eq = [], []
    A_le, B_le = [], []
    row = [0.0] * n
    # x01+x02+x03...+x0k = 1 (first constraint)
    for j in range(1, k + 1):
        col = x_idx.get((0, j))
        if col is not None:
            row[col] = 1.0
    A_eq.append(row)
    B_eq.append(1.0)
    # x0j+x1j+x2j...+xkj = 1 (second constraint)
    for j in range(1, k + 1):
        row = [0.0] * n
        for i in range(k + 1):
            col = x_idx.get((i, j))
            if col is not None:
                row[col] = 1.0
        A_eq.append(row)
        B_eq.append(1.0)
    # xi0+xi1+xi2...+xik <= 1 (third constraint)
    for i in range(1, k + 1):
        row = [0.0] * n
        for j in range(1, k + 1):
            col = x_idx.get((i, j))
            if col is not None:
                row[col] = 1.0
        A_le.append(row)
        B_le.append(1.0)
    best = [mst_time, None]
    def extract_path_and_cycles(x):
        next_stop = HashTable()
        for i in range(k + 1):
            for j in range(1, k + 1):
                col = x_idx.get((i, j))
                if col is not None and x[col] > 0.5:
                    next_stop.put(i, j)
        visited = [False] * (k + 1)
        route = []
        curr = 0
        visited[0] = True
        while True:
            nxt = next_stop.get(curr)
            if nxt is None or visited[nxt]:
                break
            visited[nxt] = True
            route.append(group_stops[nxt - 1])
            curr = nxt
        if len(route) == k:
            return route, []
        cycles = []
        for start_node in range(1, k + 1):
            if visited[start_node]:
                continue
            cycle = []
            c = start_node
            while c is not None and not visited[c]:
                visited[c] = True
                cycle.append(c)
                c = next_stop.get(c)
            if len(cycle) >= 2:
                cycles.append(cycle)
        return None, cycles
    
    def branch_and_bound(cur_A_eq, cur_B_eq):
        f_val, x = two_phase(C, A_le, B_le, cur_A_eq, cur_B_eq)
        if f_val is None or f_val >= best[0] - EPS:
            return
        b_col = -1
        max_frac = 0.0
        for j in range(n):
            frac = abs(x[j] - round(x[j]))
            if frac > EPS and frac > max_frac:
                max_frac = frac
                b_col = j
        if b_col == -1:
            route, cycles = extract_path_and_cycles(x)
            if route is not None:
                best[0] = f_val
                best[1] = route
                return
            if not cycles:
                return
            for cycle in cycles:
                cut = [0.0] * n
                # for ex cycle(2,3,2) we add extra constraint of : x23 + x32 <= 1 (l-1) (fourth constraint)
                for u in cycle:
                    for v in cycle:
                        if u != v:
                            col = x_idx.get((u, v))
                            if col is not None:
                                cut[col] = 1.0
                A_le.append(cut)
                B_le.append(float(len(cycle) - 1))
            branch_and_bound(cur_A_eq, cur_B_eq)
            return
        fix = [0.0] * n
        fix[b_col] = 1.0
        branch_and_bound(cur_A_eq + [fix], cur_B_eq + [1.0])
        branch_and_bound(cur_A_eq + [fix], cur_B_eq + [0.0])
    branch_and_bound(A_eq, B_eq)
    return best[1], best[0]
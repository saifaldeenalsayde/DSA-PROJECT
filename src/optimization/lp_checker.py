import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.core.hash_table import HashTable

EPS = 1e-9

def calc_stops_time(stops, get_distance, speed_mps):
    if len(stops) <= 1:
        return 0.0
    total_dist = 0.0
    for i in range(len(stops) - 1):
        u = stops[i]["node_id"]
        v = stops[i + 1]["node_id"]
        d = get_distance(u, v)
        if d is None or d == float("inf"):
            return float("inf")
        total_dist += d
    return total_dist / speed_mps

def pivot(table, basis, pivot_row, pivot_col):
    num_rows = len(table)
    num_cols = len(table[0])
    pv = table[pivot_row][pivot_col]
    for j in range(num_cols):
        table[pivot_row][j] /= pv
    for r in range(num_rows):
        if r == pivot_row:
            continue
        factor = table[r][pivot_col]
        if abs(factor) > 1e-12:
            for j in range(num_cols):
                table[r][j] -= factor * table[pivot_row][j]
            if -1e-12 < table[r][num_cols - 1] < 0.0:
                table[r][num_cols - 1] = 0.0
    basis[pivot_row] = pivot_col

def run_simplex(table, basis, rhs_col):
    m = len(table) - 1
    for step in range(5000):
        enter_col = -1
        for j in range(rhs_col):
            if table[m][j] < -EPS:
                enter_col = j
                break
        if enter_col == -1:
            return True
        leave_row = -1
        min_ratio = float("inf")
        for r in range(m):
            val = table[r][enter_col]
            if val > EPS:
                ratio = table[r][rhs_col] / val
                if ratio < min_ratio - EPS:
                    min_ratio = ratio
                    leave_row = r
                elif abs(ratio - min_ratio) <= EPS:
                    if leave_row == -1 or basis[r] < basis[leave_row]:
                        leave_row = r
        if leave_row == -1:
            return False
        pivot(table, basis, leave_row, enter_col)
    return False

def solve_lp(c, A_ub, b_ub, A_eq, b_eq):
    n = len(c)
    m_ub = len(A_ub)
    m_eq = len(A_eq)
    m = m_ub + m_eq
    art_start = n + m_ub
    rhs_col = art_start + m_eq
    table = [[0.0] * (rhs_col + 1) for i in range(m + 1)]
    basis = []
    for r in range(m_ub):
        for j in range(n):
            table[r][j] = A_ub[r][j]
        table[r][n + r] = 1.0
        table[r][rhs_col] = b_ub[r]
        basis.append(n + r)
    for idx in range(m_eq):
        r = m_ub + idx
        for j in range(n):
            table[r][j] = A_eq[idx][j]
        table[r][art_start + idx] = 1.0
        table[r][rhs_col] = b_eq[idx]
        basis.append(art_start + idx)
    for idx in range(m_eq):
        table[m][art_start + idx] = 1.0
    for r in range(m_ub, m):
        for j in range(rhs_col + 1):
            table[m][j] -= table[r][j]
    if not run_simplex(table, basis, rhs_col):
        return None, None
    if -table[m][rhs_col] > 1e-6:
        return None, None
    keep_rows = []
    for r in range(m):
        if basis[r] >= art_start:
            piv_col = -1
            for j in range(art_start):
                if abs(table[r][j]) > EPS:
                    piv_col = j
                    break
            if piv_col != -1:
                table[r][rhs_col] = 0.0
                pivot(table, basis, r, piv_col)
                keep_rows.append(r)
        else:
            keep_rows.append(r)
    new_m = len(keep_rows)
    new_rhs = art_start
    table2 = []
    basis2 = []
    for r in keep_rows:
        row = table[r][:art_start] + [table[r][rhs_col]]
        table2.append(row)
        basis2.append(basis[r])
    obj = [0.0] * (new_rhs + 1)
    for j in range(n):
        obj[j] = c[j]
    for r in range(new_m):
        b_var = basis2[r]
        if b_var < n and abs(c[b_var]) > 1e-12:
            cb = c[b_var]
            for j in range(new_rhs + 1):
                obj[j] -= cb * table2[r][j]
    table2.append(obj)
    if not run_simplex(table2, basis2, new_rhs):
        return None, None
    x = [0.0] * n
    for r in range(new_m):
        if basis2[r] < n:
            val = table2[r][new_rhs]
            x[basis2[r]] = 0.0 if abs(val) < EPS else val
    opt_val = -table2[new_m][new_rhs]
    return opt_val, x
def lp_check_group(start_stop, group_stops, get_distance, speed_mps, mst_time):
    k = len(group_stops)
    if k <= 1 or k > 5:
        return None, mst_time
    stops = [start_stop] + group_stops
    edge_idx = HashTable()
    c = []
    for i in range(k + 1):
        for j in range(1, k + 1):
            if i == j:
                continue
            d = get_distance(stops[i]["node_id"], stops[j]["node_id"])
            if d is None or d == float("inf"):
                continue
            edge_idx.put((i, j), len(c))
            c.append(d / speed_mps)
    num_x = len(c)
    for i in range(1, k + 1):
        c.append(0.0)
    num_vars = len(c)
    A_eq = []
    b_eq = []
    A_ub = []
    b_ub = []
    row = [0.0] * num_vars
    for j in range(1, k + 1):
        idx = edge_idx.get((0, j))
        if idx is not None:
            row[idx] = 1.0
    A_eq.append(row)
    b_eq.append(1.0)
    for j in range(1, k + 1):
        row = [0.0] * num_vars
        for i in range(k + 1):
            idx = edge_idx.get((i, j))
            if idx is not None:
                row[idx] = 1.0
        A_eq.append(row)
        b_eq.append(1.0)
    for i in range(1, k + 1):
        row = [0.0] * num_vars
        for j in range(1, k + 1):
            idx = edge_idx.get((i, j))
            if idx is not None:
                row[idx] = 1.0
        A_ub.append(row)
        b_ub.append(1.0)
    for i in range(1, k + 1):
        for j in range(1, k + 1):
            if i == j:
                continue
            idx = edge_idx.get((i, j))
            if idx is None:
                continue
            row = [0.0] * num_vars
            row[num_x + (i - 1)] = 1.0
            row[num_x + (j - 1)] = -1.0
            row[idx] = float(k)
            A_ub.append(row)
            b_ub.append(float(k - 1))
    for i in range(1, k + 1):
        row = [0.0] * num_vars
        row[num_x + (i - 1)] = 1.0
        A_ub.append(row)
        b_ub.append(float(k - 1))
    best = [mst_time, None]
    def extract_order(x):
        next_of = HashTable()
        for i in range(k + 1):
            for j in range(1, k + 1):
                idx = edge_idx.get((i, j))
                if idx is not None and x[idx] > 0.5:
                    next_of.put(i, j)
        order = []
        curr = 0
        for step in range(k):
            nxt = next_of.get(curr)
            if nxt is None:
                return None
            curr = nxt
            order.append(group_stops[curr - 1])
        return order
    def branch_and_bound(cur_A_eq, cur_b_eq):
        opt_val, x = solve_lp(c, A_ub, b_ub, cur_A_eq, cur_b_eq)
        if opt_val is None or opt_val >= best[0] - 1e-7:
            return
        branch_var = -1
        best_frac = 0.0
        for j in range(num_x):
            frac = abs(x[j] - round(x[j]))
            if frac > 1e-5 and frac > best_frac:
                best_frac = frac
                branch_var = j
        if branch_var == -1:
            order = extract_order(x)
            if order is not None:
                best[0] = opt_val
                best[1] = order
            return
        fix_row = [0.0] * num_vars
        fix_row[branch_var] = 1.0
        branch_and_bound(cur_A_eq + [fix_row], cur_b_eq + [1.0])
        branch_and_bound(cur_A_eq + [fix_row], cur_b_eq + [0.0])
    branch_and_bound(A_eq, b_eq)
    return best[1], best[0]
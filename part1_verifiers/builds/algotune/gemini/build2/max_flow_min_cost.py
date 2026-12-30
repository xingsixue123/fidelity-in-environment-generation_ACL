import networkx as nx
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csc_matrix


def _parse_real_2d(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        arr_raw = obj
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        if nrows == 0:
            return np.empty((0, ncols), dtype=np.float64)
        arr_raw = np.asarray(obj)
    else:
        return None
    if arr_raw.ndim != 2 or arr_raw.shape != (nrows, ncols):
        return None
    if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
        return None
    arr = arr_raw.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _solve_mcmf_reference(cap: np.ndarray, cost: np.ndarray, s: int, t: int):
    n = cap.shape[0]
    if s == t:
        return 0.0, 0.0

    # Primary: networkx.max_flow_min_cost (exact and fast for integer/typical graphs)
    try:
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if cap[i, j] > 0:
                    G.add_edge(i, j, capacity=float(cap[i, j]), weight=float(cost[i, j]))
        flow_dict = nx.max_flow_min_cost(G, s, t, capacity="capacity", weight="weight")
        ref_flow = 0.0
        for v, fl in flow_dict.get(s, {}).items():
            ref_flow += float(fl)
        for u in flow_dict:
            if s in flow_dict[u]:
                ref_flow -= float(flow_dict[u][s])
        ref_cost = float(nx.cost_of_flow(G, flow_dict, weight="weight"))
        return ref_flow, ref_cost
    except Exception:
        pass

    # Fallback: two-stage LP via HiGHS (handles arbitrary floating-point capacities/costs)
    edges = [(i, j) for i in range(n) for j in range(n) if cap[i, j] > 0 and i != j]
    m = len(edges)
    if m == 0:
        return 0.0, 0.0

    bounds = [(0.0, float(cap[i, j])) for (i, j) in edges]
    # Stage 1: maximize net outflow from s subject to flow conservation at v not in {s, t}
    c_max = np.zeros(m, dtype=np.float64)
    rows, cols, vals = [], [], []
    node_to_row = {}
    r_idx = 0
    for v in range(n):
        if v != s and v != t:
            node_to_row[v] = r_idx
            r_idx += 1
    for e_idx, (i, j) in enumerate(edges):
        if i == s:
            c_max[e_idx] -= 1.0
        if j == s:
            c_max[e_idx] += 1.0
        if i in node_to_row:
            rows.append(node_to_row[i])
            cols.append(e_idx)
            vals.append(-1.0)
        if j in node_to_row:
            rows.append(node_to_row[j])
            cols.append(e_idx)
            vals.append(1.0)
    A_eq = csc_matrix((vals, (rows, cols)), shape=(r_idx, m))
    b_eq = np.zeros(r_idx, dtype=np.float64)
    res1 = linprog(c_max, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res1.success:
        raise RuntimeError("Max flow LP failed")
    ref_flow = float(-res1.fun)

    # Stage 2: minimize cost subject to achieving ref_flow
    c_cost = np.array([float(cost[i, j]) for (i, j) in edges], dtype=np.float64)
    rows2 = list(rows)
    cols2 = list(cols)
    vals2 = list(vals)
    for e_idx, (i, j) in enumerate(edges):
        if i == s:
            rows2.append(r_idx)
            cols2.append(e_idx)
            vals2.append(1.0)
        if j == s:
            rows2.append(r_idx)
            cols2.append(e_idx)
            vals2.append(-1.0)
    A_eq2 = csc_matrix((vals2, (rows2, cols2)), shape=(r_idx + 1, m))
    b_eq2 = np.append(b_eq, ref_flow)
    res2 = linprog(c_cost, A_eq=A_eq2, b_eq=b_eq2, bounds=bounds, method="highs")
    if not res2.success:
        raise RuntimeError("Min cost LP failed")
    return ref_flow, float(res2.fun)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("capacity", "cost", "s", "t"):
            if key not in problem:
                return False

        cap = np.asarray(problem["capacity"], dtype=np.float64)
        cost = np.asarray(problem["cost"], dtype=np.float64)
        if cap.ndim != 2 or cost.ndim != 2 or cap.shape[0] != cap.shape[1] or cap.shape != cost.shape:
            return False
        if not np.all(np.isfinite(cap)) or not np.all(np.isfinite(cost)):
            return False
        n = cap.shape[0]

        s_raw, t_raw = problem["s"], problem["t"]
        if isinstance(s_raw, (bool, np.bool_)) or not isinstance(s_raw, (int, np.integer)):
            return False
        if isinstance(t_raw, (bool, np.bool_)) or not isinstance(t_raw, (int, np.integer)):
            return False
        s, t = int(s_raw), int(t_raw)
        if not (0 <= s < n and 0 <= t < n):
            return False

        flow = _parse_real_2d(solution, n, n)
        if flow is None:
            return False

        # 1. Non-negativity and capacity constraints
        if float(np.min(flow)) < -1e-6:
            return False
        cap_tol = 1e-6 * np.maximum(1.0, cap)
        if np.any(flow > cap + cap_tol):
            return False
        zero_cap = cap <= 0.0
        if np.any(zero_cap) and float(np.max(np.abs(flow[zero_cap]))) > 1e-6:
            return False

        # 2. Flow conservation at every intermediate node v != s, t
        out_flow = np.sum(flow, axis=1)
        in_flow = np.sum(flow, axis=0)
        incident_cap = np.sum(cap, axis=1) + np.sum(cap, axis=0)
        for v in range(n):
            if v == s or v == t:
                continue
            tol_v = 1e-6 * max(1.0, float(incident_cap[v]))
            if abs(float(in_flow[v] - out_flow[v])) > tol_v:
                return False

        flow_val = float(out_flow[s] - in_flow[s])
        total_cost = float(np.sum(flow * cost))

        # 3. Optimality (maximum flow value AND minimum total cost)
        ref_flow, ref_cost = _solve_mcmf_reference(cap, cost, s, t)

        flow_tol = 1e-6 * max(1.0, abs(ref_flow))
        if abs(flow_val - ref_flow) > flow_tol:
            return False

        cost_tol = 1e-6 * max(1.0, abs(ref_cost))
        if total_cost > ref_cost + cost_tol:
            return False
        if total_cost < ref_cost - cost_tol:
            # Cannot beat optimal cost on a feasible maximum flow beyond tolerance
            return False

        return True
    except Exception:
        return False

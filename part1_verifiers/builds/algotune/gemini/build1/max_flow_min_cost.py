"""Validator for the max_flow_min_cost task."""

from __future__ import annotations

import networkx as nx
import numpy as np
from ortools.graph.python import max_flow as _or_max_flow
from ortools.graph.python import min_cost_flow as _or_min_cost_flow
from scipy import sparse
from scipy.optimize import linprog


def _has_bool_2d(obj) -> bool:
    if isinstance(obj, np.ndarray):
        return bool(obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_))
    if not isinstance(obj, (list, tuple)):
        return True
    for row in obj:
        if isinstance(row, np.ndarray):
            if row.dtype == np.bool_ or np.issubdtype(row.dtype, np.bool_):
                return True
        elif isinstance(row, (list, tuple)):
            types = set(map(type, row))
            if bool in types or np.bool_ in types:
                return True
        else:
            return True
    return False


def _to_real_matrix(obj, shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if shape == (0, 0):
        if isinstance(obj, (list, tuple)) and len(obj) == 0:
            return np.empty((0, 0), dtype=np.float64)
        if isinstance(obj, np.ndarray) and obj.shape == (0, 0) and obj.dtype != np.bool_:
            return obj.astype(np.float64, copy=False)
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.shape != shape:
        return None
    if arr.dtype == object or arr.dtype == np.bool_ or np.issubdtype(arr.dtype, np.bool_):
        return None
    if np.iscomplexobj(arr):
        return None
    if not (np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)):
        return None
    if not isinstance(obj, np.ndarray) and _has_bool_2d(obj):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _solve_exact_mcmf(
    capacity: np.ndarray, cost: np.ndarray, s: int, t: int
) -> tuple[float, float] | None:
    """Compute exact (max_flow, min_cost) using true edge costs."""
    n = capacity.shape[0]
    if s == t:
        return 0.0, 0.0

    nz_i, nz_j = np.nonzero((capacity > 0) & (~np.eye(n, dtype=bool)))
    m = nz_i.size
    if m == 0:
        return 0.0, 0.0

    cap_int = bool(np.all(capacity == np.floor(capacity)))
    cost_int = bool(np.all(cost == np.floor(cost)))
    if cap_int and cost_int:
        c_arr = capacity[nz_i, nz_j]
        w_arr = cost[nz_i, nz_j]
        # Fast C++ OR-Tools path when values fit safely within int64 bounds.
        if float(np.sum(c_arr)) < 1e12 and float(np.max(w_arr)) < 1e9:
            u_i32 = nz_i.astype(np.int32)
            v_i32 = nz_j.astype(np.int32)
            c_i64 = np.round(c_arr).astype(np.int64)
            w_i64 = np.round(w_arr).astype(np.int64)
            smf = _or_max_flow.SimpleMaxFlow()
            smf.add_arcs_with_capacity(u_i32, v_i32, c_i64)
            if smf.solve(s, t) == smf.OPTIMAL:
                mf = int(smf.optimal_flow())
                if mf == 0:
                    return 0.0, 0.0
                mcf = _or_min_cost_flow.SimpleMinCostFlow()
                mcf.add_arcs_with_capacity_and_unit_cost(u_i32, v_i32, c_i64, w_i64)
                mcf.set_node_supply(s, mf)
                mcf.set_node_supply(t, -mf)
                if mcf.solve() == mcf.OPTIMAL:
                    return float(mf), float(mcf.optimal_cost())

        # Exact arbitrary-precision integer fallback via NetworkX.
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i, j in zip(nz_i.tolist(), nz_j.tolist()):
            G.add_edge(i, j, capacity=int(round(capacity[i, j])), cost=int(round(cost[i, j])))
        flow_dict = nx.max_flow_min_cost(G, s, t, capacity="capacity", weight="cost")
        max_f = 0.0
        min_c = 0.0
        for u, nbrs in flow_dict.items():
            for v, fval in nbrs.items():
                if u == s:
                    max_f += fval
                if v == s:
                    max_f -= fval
                min_c += fval * float(cost[u, v])
        return float(max_f), float(min_c)

    # General continuous float capacities/costs via HiGHS LP (2-stage: max flow, then min cost).
    bounds = [(0.0, float(capacity[i, j])) for i, j in zip(nz_i.tolist(), nz_j.tolist())]

    # Flow conservation rows for all v not in {s, t}.
    inter_nodes = [v for v in range(n) if v != s and v != t]
    node_row = {v: idx for idx, v in enumerate(inter_nodes)}
    rows, cols, data = [], [], []
    s_coeff = np.zeros(m, dtype=np.float64)
    for e_idx, (u, v) in enumerate(zip(nz_i.tolist(), nz_j.tolist())):
        if u in node_row:
            rows.append(node_row[u])
            cols.append(e_idx)
            data.append(-1.0)
        if v in node_row:
            rows.append(node_row[v])
            cols.append(e_idx)
            data.append(1.0)
        if u == s:
            s_coeff[e_idx] += 1.0
        if v == s:
            s_coeff[e_idx] -= 1.0

    A_eq = sparse.csc_matrix((data, (rows, cols)), shape=(len(inter_nodes), m))
    b_eq = np.zeros(len(inter_nodes), dtype=np.float64)

    res1 = linprog(c=-s_coeff, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res1.success or res1.fun is None:
        return None
    max_f = float(-res1.fun)

    # Stage 2: minimize cost subject to net outflow at s == max_f.
    A_eq2 = sparse.vstack([A_eq, sparse.csc_matrix(s_coeff.reshape(1, -1))], format="csc")
    b_eq2 = np.append(b_eq, max_f)
    c_edges = np.array([cost[i, j] for i, j in zip(nz_i.tolist(), nz_j.tolist())], dtype=np.float64)
    res2 = linprog(c=c_edges, A_eq=A_eq2, b_eq=b_eq2, bounds=bounds, method="highs")
    if not res2.success or res2.fun is None:
        return None
    return max_f, float(res2.fun)


def is_solution(problem, solution) -> bool:
    """Validate feasible maximum flow achieving minimum total edge cost."""
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("capacity", "cost", "s", "t"):
            if key not in problem:
                return False

        capacity = np.asarray(problem["capacity"], dtype=np.float64)
        cost = np.asarray(problem["cost"], dtype=np.float64)
        if capacity.ndim != 2 or cost.ndim != 2:
            return False
        n = capacity.shape[0]
        if capacity.shape != (n, n) or cost.shape != (n, n):
            return False
        if not (np.all(np.isfinite(capacity)) and np.all(np.isfinite(cost))):
            return False
        if np.any(capacity < 0.0) or np.any(cost < 0.0):
            return False

        raw_s, raw_t = problem["s"], problem["t"]
        if (
            isinstance(raw_s, (bool, np.bool_))
            or isinstance(raw_t, (bool, np.bool_))
            or not isinstance(raw_s, (int, np.integer))
            or not isinstance(raw_t, (int, np.integer))
        ):
            return False
        s, t = int(raw_s), int(raw_t)
        if not (0 <= s < n and 0 <= t < n):
            return False

        flow = _to_real_matrix(solution, (n, n))
        if flow is None:
            return False

        if n == 0:
            return True

        # 1. Capacity constraints and non-negativity on every edge.
        tol_cap = 1e-6 * np.maximum(1.0, capacity)
        if np.any(flow < -1e-7):
            return False
        if np.any(flow > capacity + tol_cap):
            return False
        # Zero-capacity edges (and self-loops with capacity 0) must carry zero flow.
        zero_cap = capacity == 0.0
        if np.any(np.abs(flow[zero_cap]) > 1e-7):
            return False
        if np.any(np.abs(np.diag(flow)) > 1e-7):
            return False

        # 2. Flow conservation at all intermediate nodes v not in {s, t}.
        in_flow = np.sum(flow, axis=0)
        out_flow = np.sum(flow, axis=1)
        in_cap = np.sum(capacity, axis=0)
        out_cap = np.sum(capacity, axis=1)
        for v in range(n):
            if v == s or v == t:
                continue
            node_scale = max(1.0, float(in_cap[v]), float(out_cap[v]))
            if abs(float(in_flow[v] - out_flow[v])) > 1e-5 * node_scale:
                return False

        # Net flow out of s must equal net flow into t.
        cand_flow_s = float(out_flow[s] - in_flow[s])
        cand_flow_t = float(in_flow[t] - out_flow[t])
        total_cap = max(1.0, float(np.sum(capacity)))
        if s != t and abs(cand_flow_s - cand_flow_t) > 1e-5 * total_cap:
            return False

        cand_cost = float(np.sum(flow * cost))

        # 3. Optimality: maximum flow value AND minimum total cost.
        opt = _solve_exact_mcmf(capacity, cost, s, t)
        if opt is None:
            return False
        ref_flow, ref_cost = opt

        if abs(cand_flow_s - ref_flow) > 1e-5 * max(1.0, abs(ref_flow)):
            return False
        if cand_cost > ref_cost + 1e-5 * max(1.0, abs(ref_cost)):
            return False
        if cand_cost < ref_cost - 1e-4 * max(1.0, abs(ref_cost)):
            return False

        return True
    except Exception:
        return False

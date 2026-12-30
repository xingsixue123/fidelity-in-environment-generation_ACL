"""Validator for max_flow_min_cost."""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np


def _parse_real_2d(obj: Any, expected_shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2 or arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        for row in obj:
            if not isinstance(row, (list, tuple, np.ndarray)):
                return None
            if isinstance(row, (list, tuple)) and any(isinstance(v, (bool, np.bool_)) for v in row):
                return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("capacity", "cost", "s", "t"):
            if key not in problem:
                return False

        capacity = np.asarray(problem["capacity"], dtype=np.float64)
        cost = np.asarray(problem["cost"], dtype=np.float64)
        s_raw = problem["s"]
        t_raw = problem["t"]

        if isinstance(s_raw, (bool, np.bool_)) or not isinstance(s_raw, (int, np.integer)):
            return False
        if isinstance(t_raw, (bool, np.bool_)) or not isinstance(t_raw, (int, np.integer)):
            return False
        s = int(s_raw)
        t = int(t_raw)

        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1]:
            return False
        n = capacity.shape[0]
        if cost.shape != (n, n):
            return False
        if not (np.all(np.isfinite(capacity)) and np.all(np.isfinite(cost))):
            return False
        if n == 0:
            F = _parse_real_2d(solution, (0, 0))
            return F is not None
        if not (0 <= s < n and 0 <= t < n):
            return False

        F = _parse_real_2d(solution, (n, n))
        if F is None:
            return False

        cap_scale = max(1.0, float(np.max(np.abs(capacity))))
        tol = 1e-7 * cap_scale

        # 1. Non-negativity and capacity constraints (also forbids flow on zero-capacity edges)
        if np.any(F < -tol):
            return False
        if np.any(F > capacity + tol):
            return False

        # 2. Flow conservation at all intermediate vertices v not in {s, t}
        in_flow = np.sum(F, axis=0)
        out_flow = np.sum(F, axis=1)
        for v in range(n):
            if v == s or v == t:
                continue
            node_scale = max(1.0, float(in_flow[v]), float(out_flow[v]))
            if abs(float(in_flow[v] - out_flow[v])) > 1e-7 * node_scale:
                return False

        sol_cost = float(np.sum(F * cost))

        if s == t:
            # No flow needed from s to s; minimum cost with non-negative edge costs is 0
            return bool(sol_cost <= 1e-5 * max(1.0, float(np.max(np.abs(cost))) * cap_scale))

        sol_flow_s = float(out_flow[s] - in_flow[s])
        sol_flow_t = float(in_flow[t] - out_flow[t])
        if abs(sol_flow_s - sol_flow_t) > 1e-5 * max(1.0, abs(sol_flow_s), abs(sol_flow_t)):
            return False

        # 3. Compute exact true maximum flow with minimum cost using edge weights = cost[i][j]
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        nz_i, nz_j = np.nonzero(capacity > 0)
        for i, j in zip(nz_i.tolist(), nz_j.tolist()):
            G.add_edge(i, j, capacity=float(capacity[i, j]), weight=float(cost[i, j]))

        ref_flow_dict = nx.max_flow_min_cost(G, s, t, capacity="capacity", weight="weight")
        ref_flow = float(sum(ref_flow_dict[s].values()) - sum(ref_flow_dict[u].get(s, 0.0) for u in ref_flow_dict))
        ref_cost = 0.0
        for u, nbrs in ref_flow_dict.items():
            for v, fl in nbrs.items():
                if fl != 0:
                    ref_cost += float(fl) * float(cost[u, v])

        if abs(sol_flow_s - ref_flow) > 1e-5 * max(1.0, abs(ref_flow)):
            return False
        if abs(sol_cost - ref_cost) > 1e-5 * max(1.0, abs(ref_cost)):
            return False

        return True
    except Exception:
        return False

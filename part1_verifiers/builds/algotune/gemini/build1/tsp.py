"""Validator for the tsp task."""

from __future__ import annotations

import numpy as np
from ortools.sat.python import cp_model
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp


def _parse_int_1d(obj) -> list[int] | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if np.issubdtype(obj.dtype, np.integer):
            return [int(v) for v in obj.tolist()]
        if obj.dtype == object:
            out = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                    return None
                out.append(int(v))
            return out
        return None

    out = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def _held_karp_atsp(dist: np.ndarray) -> float:
    """Exact Asymmetric TSP optimal tour cost via Held-Karp DP for small n (2 <= n <= 11)."""
    n = dist.shape[0]
    m = n - 1
    full_mask = (1 << m) - 1
    inf = float("inf")
    dp = np.full((1 << m, m), inf, dtype=np.float64)
    for u in range(m):
        dp[1 << u, u] = dist[0, u + 1]

    # Pre-extract distances among cities 1..n-1.
    sub = dist[1:, 1:]
    for mask in range(1, full_mask + 1):
        row = dp[mask]
        for u in range(m):
            if not (mask & (1 << u)):
                continue
            cost_u = row[u]
            if not np.isfinite(cost_u):
                continue
            rem = full_mask ^ mask
            while rem:
                bit = rem & -rem
                v = bit.bit_length() - 1
                cand = cost_u + sub[u, v]
                nmask = mask | bit
                if cand < dp[nmask, v]:
                    dp[nmask, v] = cand
                rem ^= bit

    return float(np.min(dp[full_mask] + dist[1:, 0]))


def _cpsat_atsp_int(dist_int: np.ndarray, hint_tour: list[int]) -> float | None:
    """Exact Asymmetric TSP optimal cost for integer distance matrices via deterministic CP-SAT."""
    n = dist_int.shape[0]
    model = cp_model.CpModel()
    x = {
        (i, j): model.NewBoolVar(f"x_{i}_{j}")
        for i in range(n)
        for j in range(n)
        if i != j
    }
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(
        sum(int(dist_int[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j)
    )

    # Warm-start with the candidate tour to accelerate branch-and-bound pruning.
    hint_edges = {(hint_tour[k], hint_tour[k + 1]) for k in range(n)}
    for edge, var in x.items():
        model.AddHint(var, 1 if edge in hint_edges else 0)

    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        return float(round(solver.ObjectiveValue()))
    return None


def _dfj_milp_atsp(dist: np.ndarray) -> float | None:
    """Exact Asymmetric TSP optimal cost for general float distance matrices via DFJ lazy cuts."""
    n = dist.shape[0]
    edges = [(i, j) for i in range(n) for j in range(n) if i != j]
    m = len(edges)
    c = np.array([dist[i, j] for i, j in edges], dtype=np.float64)

    # Degree constraints: each node has out-degree 1 and in-degree 1.
    rows, cols, data = [], [], []
    for e_idx, (i, j) in enumerate(edges):
        rows.append(i)
        cols.append(e_idx)
        data.append(1.0)
        rows.append(n + j)
        cols.append(e_idx)
        data.append(1.0)
    lb = [1.0] * (2 * n)
    ub = [1.0] * (2 * n)
    n_cons = 2 * n

    for _ in range(500):
        A = sparse.csc_matrix((data, (rows, cols)), shape=(n_cons, m))
        res = milp(
            c=c,
            integrality=np.ones(m, dtype=np.int8),
            bounds=Bounds(0.0, 1.0),
            constraints=LinearConstraint(A, lb, ub),
            options={"mip_rel_gap": 1e-9, "mip_abs_gap": 1e-9},
        )
        if res.status != 0 or res.x is None:
            return None

        # Extract successor map and find subtours.
        nxt = {}
        for e_idx, val in enumerate(res.x):
            if val > 0.5:
                i, j = edges[e_idx]
                nxt[i] = j
        visited = [False] * n
        cycles = []
        for start in range(n):
            if visited[start]:
                continue
            cyc = []
            cur = start
            while not visited[cur]:
                visited[cur] = True
                cyc.append(cur)
                cur = nxt[cur]
            cycles.append(cyc)

        if len(cycles) == 1:
            return float(res.fun)

        # Add DFJ subtour elimination constraints for all subtours.
        for cyc in cycles:
            cyc_set = set(cyc)
            for e_idx, (i, j) in enumerate(edges):
                if i in cyc_set and j in cyc_set:
                    rows.append(n_cons)
                    cols.append(e_idx)
                    data.append(1.0)
            lb.append(-np.inf)
            ub.append(float(len(cyc) - 1))
            n_cons += 1

    return None


def is_solution(problem, solution) -> bool:
    """Validate TSP Hamiltonian tour starting/ending at the same city with minimum directed cost."""
    try:
        if not isinstance(problem, (list, tuple, np.ndarray)):
            return False
        dist = np.asarray(problem, dtype=np.float64)
        if dist.ndim != 2 or dist.shape[0] != dist.shape[1] or not np.all(np.isfinite(dist)):
            return False
        n = dist.shape[0]

        tour = _parse_int_1d(solution)
        if tour is None:
            return False

        if n == 0:
            return len(tour) == 0
        if n == 1:
            return tour == [0, 0]

        # 1. Valid Hamiltonian cycle: length n + 1, returns to origin, visits every city once.
        if len(tour) != n + 1:
            return False
        if tour[0] != tour[-1]:
            return False
        body = tour[:-1]
        if any(c < 0 or c >= n for c in body):
            return False
        if len(set(body)) != n:
            return False

        # 2. Directed tour cost.
        cand_cost = float(sum(dist[tour[k], tour[k + 1]] for k in range(n)))

        # 3. Exact optimal tour cost.
        is_int = bool(np.all(dist == np.floor(dist)))
        if n <= 11:
            opt_cost = _held_karp_atsp(dist)
        elif is_int:
            opt_cost = _cpsat_atsp_int(np.round(dist).astype(np.int64), tour)
        else:
            opt_cost = _dfj_milp_atsp(dist)

        if opt_cost is None or not np.isfinite(opt_cost):
            return False

        if is_int:
            return bool(abs(cand_cost - opt_cost) <= 1e-6)
        tol = 1e-5 * max(1.0, abs(opt_cost))
        return bool(cand_cost <= opt_cost + tol)
    except Exception:
        return False

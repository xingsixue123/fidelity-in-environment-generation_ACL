import math
import numpy as np
from ortools.sat.python import cp_model


def _parse_int_1d(obj):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.integer):
            return None
        return [int(x) for x in obj.tolist()]
    if isinstance(obj, (list, tuple)):
        out = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
                return None
            out.append(int(item))
        return out
    return None


def _held_karp_opt(D: np.ndarray) -> float:
    """Exact Held-Karp DP for arbitrary (possibly asymmetric, float) distance matrices (small n)."""
    n = D.shape[0]
    if n <= 1:
        return 0.0
    m = n - 1
    full_mask = (1 << m) - 1
    INF = float("inf")
    dp = np.full((1 << m, m), INF, dtype=np.float64)
    for i in range(m):
        dp[1 << i, i] = D[0, i + 1]
    for mask in range(1, full_mask + 1):
        # Iterate set bits as last visited city u
        sub = mask
        while sub:
            lsb = sub & -sub
            u = lsb.bit_length() - 1
            sub ^= lsb
            cost_u = dp[mask, u]
            if cost_u == INF:
                continue
            rem = full_mask ^ mask
            while rem:
                lsb2 = rem & -rem
                v = lsb2.bit_length() - 1
                rem ^= lsb2
                nmask = mask | lsb2
                ncost = cost_u + D[u + 1, v + 1]
                if ncost < dp[nmask, v]:
                    dp[nmask, v] = ncost
    best = INF
    for u in range(m):
        total = dp[full_mask, u] + D[u + 1, 0]
        if total < best:
            best = total
    return float(best)


def _cpsat_opt_int(D_int: np.ndarray, hint_tour: list[int]) -> int:
    n = D_int.shape[0]
    model = cp_model.CpModel()
    x = {
        (i, j): model.NewBoolVar(f"x_{i}_{j}")
        for i in range(n)
        for j in range(n)
        if i != j
    }
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(
        sum(int(D_int[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j)
    )

    # Provide candidate tour as warm-start hint to speed up optimality proof
    hint_edges = {(hint_tour[k], hint_tour[k + 1]) for k in range(n)}
    for edge, var in x.items():
        model.AddHint(var, 1 if edge in hint_edges else 0)

    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        raise RuntimeError(f"CP-SAT did not reach optimality: {status}")
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=np.float64)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or not np.all(np.isfinite(D)):
            return False
        n = D.shape[0]

        tour = _parse_int_1d(solution)
        if tour is None:
            return False

        if n == 0:
            return bool(len(tour) == 0)
        if n == 1:
            return bool(tour == [0, 0] or tour == [0])

        # Valid Hamiltonian cycle: length n+1, starts and ends at same city, visits each city 0..n-1 once
        if len(tour) != n + 1:
            return False
        if tour[0] != tour[-1]:
            return False
        visited = tour[:-1]
        if any(c < 0 or c >= n for c in visited):
            return False
        if len(set(visited)) != n:
            return False

        # Compute directed tour cost (handles asymmetric distance matrices)
        cand_cost = sum(float(D[tour[i], tour[i + 1]]) for i in range(n))
        if not math.isfinite(cand_cost):
            return False

        # Check whether distance matrix is exact integers
        is_int_matrix = bool(np.all(D == np.rint(D)))
        if is_int_matrix and float(np.max(np.abs(D))) < 1e12:
            D_int = np.rint(D).astype(np.int64)
            cand_cost_int = sum(int(D_int[tour[i], tour[i + 1]]) for i in range(n))
            opt_cost_int = _cpsat_opt_int(D_int, tour)
            return bool(cand_cost_int == opt_cost_int)

        if n <= 14:
            opt_cost = _held_karp_opt(D)
            tol = 1e-6 * max(1.0, abs(opt_cost))
            return bool(cand_cost <= opt_cost + tol)

        # Float distance matrix with n > 14: scale to integers for CP-SAT
        max_abs = float(np.max(np.abs(D)))
        scale = 1e6 / max(1.0, max_abs)
        D_scaled = np.rint(D * scale).astype(np.int64)
        opt_scaled = _cpsat_opt_int(D_scaled, tour)
        opt_est = opt_scaled / scale
        tol = max(1e-5 * max(1.0, abs(opt_est)), n / scale)
        return bool(cand_cost <= opt_est + tol)
    except Exception:
        return False

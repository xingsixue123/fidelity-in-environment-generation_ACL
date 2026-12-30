"""Validator for the tsp task.

Solution: a closed tour [c0, c1, ..., c_{n-1}, c0] visiting every city exactly once (length n+1, first ==
last).  Any starting city is accepted (a rotation describes the same cycle); the direction matters
because the distance matrix may be asymmetric.  The tour cost must equal the optimal cost, which is
computed exactly with OR-tools CP-SAT (AddCircuit, same model as the reference) warm-started with the
submitted tour; an assignment-problem lower bound is used as a fast exit when it already proves
optimality.
"""
import numbers

import numpy as np


def _as_int(x):
    if isinstance(x, (bool, np.bool_)):
        return None
    if isinstance(x, (numbers.Integral, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)) and float(x).is_integer():
        return int(x)
    return None


def _optimal_cost(D, tour_edges):
    """Exact optimum with CP-SAT (integral distance matrices only); None if not applicable."""
    if not bool(np.all(D == np.round(D))):
        return None
    from ortools.sat.python import cp_model
    n = D.shape[0]
    model = cp_model.CpModel()
    x = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                x[i, j] = model.NewBoolVar(f"x{i}_{j}")
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(int(D[i, j]) * x[i, j] for (i, j) in x))
    for (i, j), var in x.items():
        model.AddHint(var, 1 if (i, j) in tour_edges else 0)
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        return float(solver.ObjectiveValue())
    return None


def _optimal_cost_float(D):
    """Exact Held-Karp fallback for (small) non-integral matrices."""
    n = D.shape[0]
    if n > 16:
        return None
    INF = float("inf")
    dp = [[INF] * n for _ in range(1 << n)]
    dp[1][0] = 0.0
    for mask in range(1 << n):
        if not (mask & 1):
            continue
        for j in range(n):
            cur = dp[mask][j]
            if cur == INF or not (mask >> j) & 1:
                continue
            for k in range(n):
                if (mask >> k) & 1:
                    continue
                nm = mask | (1 << k)
                val = cur + D[j, k]
                if val < dp[nm][k]:
                    dp[nm][k] = val
    full = (1 << n) - 1
    return min(dp[full][j] + D[j, 0] for j in range(1, n))


def _check(problem, solution):
    D = np.asarray(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        return False
    n = D.shape[0]
    if solution is None or isinstance(solution, (str, bytes, dict)):
        return False
    tour = list(solution)
    if n <= 1:
        return len(tour) == 2 and all(_as_int(t) == 0 for t in tour)
    if len(tour) != n + 1:
        return False
    tour = [_as_int(t) for t in tour]
    if any(t is None for t in tour):
        return False
    if tour[0] != tour[-1]:
        return False
    body = tour[:-1]
    if sorted(body) != list(range(n)):
        return False

    cost = float(sum(D[body[i], body[(i + 1) % n]] for i in range(n)))
    if not np.isfinite(cost):
        return False
    tol = 1e-9 * max(1.0, abs(cost))

    # fast lower bound: assignment relaxation
    from scipy.optimize import linear_sum_assignment
    Dm = D.copy()
    big = float(np.abs(D).sum()) * 10.0 + 1.0
    np.fill_diagonal(Dm, big)
    r, c = linear_sum_assignment(Dm)
    lb = float(Dm[r, c].sum())
    if cost <= lb + tol:
        return True

    tour_edges = {(body[i], body[(i + 1) % n]) for i in range(n)}
    opt = _optimal_cost(D, tour_edges)
    if opt is None:
        opt = _optimal_cost_float(D)
        if opt is None:
            return False
    return bool(cost <= opt + tol)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

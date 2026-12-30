import numpy as np


def _held_karp(D):
    n = D.shape[0]
    INF = float("inf")
    # dp[mask, last] for paths starting at 0.
    size = 1 << (n - 1)
    dp = np.full((size, n - 1), INF)
    for j in range(n - 1):
        dp[1 << j, j] = D[0, j + 1]
    for mask in range(size):
        for last in range(n - 1):
            cur = dp[mask, last]
            if not np.isfinite(cur):
                continue
            for nxt in range(n - 1):
                if mask & (1 << nxt):
                    continue
                nm = mask | (1 << nxt)
                val = cur + D[last + 1, nxt + 1]
                if val < dp[nm, nxt]:
                    dp[nm, nxt] = val
    full = size - 1
    best = INF
    for last in range(n - 1):
        if np.isfinite(dp[full, last]):
            best = min(best, dp[full, last] + D[last + 1, 0])
    return float(best)


def _optimal_tour_length(D):
    n = D.shape[0]
    if n == 0:
        return 0.0
    if n == 1:
        return 0.0
    if n == 2:
        return float(D[0, 1] + D[1, 0])
    if n <= 13:
        return _held_karp(D)
    # Exact CP-SAT formulation, mirroring the reference.
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                x[(i, j)] = model.NewBoolVar(f"x_{i}_{j}")
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(int(D[i, j]) * x[(i, j)] for (i, j) in x))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError("no tour")
    return float(solver.ObjectiveValue())


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=float)
        if D.ndim != 2 or D.shape[0] != D.shape[1]:
            return False
        n = D.shape[0]
        if not isinstance(solution, (list, tuple)) or len(solution) != n + 1:
            return False
        tour = []
        for v in solution:
            if isinstance(v, (bool, np.bool_)):
                return False
            if int(v) != v:
                return False
            iv = int(v)
            if iv < 0 or iv >= n:
                return False
            tour.append(iv)
        if tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False
        length = 0.0
        for a, b in zip(tour, tour[1:]):
            length += float(D[a, b])
        opt = _optimal_tour_length(D)
        return bool(abs(length - opt) <= 1e-6 * max(1.0, abs(opt)))
    except Exception:
        return False

"""Validator for the tsp task (asymmetric integer distance matrix, directed tour cost).

solution: list (or 1-D integer numpy array) of n+1 city indices: a closed tour that starts and ends at the same city
(the reference uses city 0; any cyclic rotation is accepted as it is the same cycle with the same cost), visits every
other city exactly once; indices must be genuine integers (no bool/float), in [0, n).
The tour's cost (sum of problem[a][b] along consecutive cities, direction matters) must equal the optimum: a CP-SAT
circuit model (the reference formulation) is solved with the submitted tour as hint; the answer is rejected iff a
strictly cheaper tour exists / is found.
"""
import numpy as np


def _as_int_list(sol):
    if isinstance(sol, np.ndarray):
        if sol.ndim != 1 or sol.dtype.kind not in 'iu':
            return None
        return [int(v) for v in sol]
    if isinstance(sol, (list, tuple)):
        out = []
        for v in sol:
            if isinstance(v, (bool, np.bool_)):
                return None
            if isinstance(v, (int, np.integer)):
                out.append(int(v))
            else:
                return None
        return out
    return None


def _optimal_or_better(D, n, tour, cost, tol=0):
    """True if no tour strictly cheaper than `cost` exists (as far as CP-SAT can tell)."""
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f'x{i}_{j}') for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    obj = sum(D[i][j] * x[i, j] for i in range(n) for j in range(n) if i != j)
    model.Minimize(obj)
    used = set(zip(tour[:-1], tour[1:]))
    for (i, j), var in x.items():
        model.AddHint(var, 1 if (i, j) in used else 0)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.max_time_in_seconds = 300.0
    solver.parameters.random_seed = 1
    status = solver.Solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        best = solver.ObjectiveValue()
        return cost <= round(best) + tol
    return False


def is_solution(problem, solution) -> bool:
    try:
        D = problem
        n = len(D)
        for row in D:
            if len(row) != n:
                return False
        tour = _as_int_list(solution)
        if tour is None:
            return False
        if n <= 1:
            return tour == [0, 0] if n == 1 else False
        if len(tour) != n + 1 or tour[0] != tour[-1]:
            return False
        if min(tour) < 0 or max(tour) >= n:
            return False
        if len(set(tour[:-1])) != n:
            return False
        M = np.asarray(D, dtype=np.float64)
        if M.shape != (n, n) or not np.all(np.isfinite(M)):
            return False
        tol = 0
        if np.all(M == np.round(M)):
            Di = [[int(v) for v in row] for row in M]
        else:  # non-integral distances: solve on a 1e-6 grid, allow rounding slack
            Di = [[int(round(v * 1e6)) for v in row] for row in M]
            tol = n
        cost = sum(Di[a][b] for a, b in zip(tour[:-1], tour[1:]))
        return bool(_optimal_or_better(Di, n, tour, cost, tol))
    except Exception:
        return False

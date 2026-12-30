"""Validator for tsp.

solution: closed tour [c0, c1, ..., c_{n-1}, c0] using every city exactly once (first == last, any start city; a rotation of the
same cycle is the same tour).  Its length sum d[c_i][c_{i+1}] must equal the optimal tour length, computed independently with
a CP-SAT circuit model (the distance matrix is asymmetric and integral, so the comparison is exact).
"""
import numpy as np


def _check(problem, solution):
    from ortools.sat.python import cp_model

    D = np.asarray(problem)
    if D.ndim != 2 or D.shape[0] != D.shape[1] or D.shape[0] < 1 or not np.all(np.isfinite(D.astype(float))):
        return False
    n = D.shape[0]
    if isinstance(solution, (dict, str, bytes)) or solution is None:
        return False
    tour = np.asarray(solution)
    if tour.ndim != 1 or tour.dtype == object or tour.dtype.kind in "USVcb":
        return False
    if tour.dtype.kind == "f":
        if not np.all(np.isfinite(tour)) or not np.all(tour == np.round(tour)):
            return False
    elif tour.dtype.kind not in "iu":
        return False
    tour = tour.astype(np.int64)
    if n == 1:
        return bool(tour.shape[0] == 2 and tour[0] == 0 and tour[1] == 0)
    if tour.shape[0] != n + 1 or tour[0] != tour[-1]:
        return False
    if tour.min() < 0 or tour.max() >= n or np.unique(tour[:-1]).shape[0] != n:
        return False
    length = float(D[tour[:-1], tour[1:]].astype(float).sum())

    integral = bool(np.all(D == np.round(D)))
    if integral:
        Di = np.round(D).astype(np.int64)
        model = cp_model.CpModel()
        x = {(i, j): model.NewBoolVar(f"x{i}_{j}") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
        model.Minimize(sum(int(Di[i, j]) * v for (i, j), v in x.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 8
        solver.parameters.random_seed = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return length <= round(solver.ObjectiveValue()) + 0.5
    # non-integral distances: scale to a fine integer grid and allow a tiny slack
    scale = 10 ** 6
    Di = np.round(D.astype(float) * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(Di[i, j]) * v for (i, j), v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 1
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return False
    return length <= solver.ObjectiveValue() / scale + n * 1e-6 + 1e-9


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

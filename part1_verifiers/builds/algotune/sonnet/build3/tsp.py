"""Validator for tsp (asymmetric/symmetric distance matrix, closed tour).

solution = list of city indices [c0, c1, ..., c_{n-1}, c0]: length n+1, first == last (the origin is the only city
visited twice), every city 0..n-1 visited exactly once otherwise. Any origin city / direction is accepted (a tour is
a cycle). The tour length sum D[c_i][c_{i+1}] must equal the optimal tour length (computed here with OR-tools CP-SAT
AddCircuit, same model as the reference, solved to proven optimality; tolerance 1e-9 relative).
n == 1 accepts [0, 0] only.
"""
import numpy as np

_CACHE = {}


def _optimal_length(D):
    from ortools.sat.python import cp_model

    key = (D.shape, D.tobytes())
    if key in _CACHE:
        return _CACHE[key]
    n = D.shape[0]
    # costs may be non-integers: scale to integers when needed
    Di = np.rint(D)
    if np.allclose(D, Di, rtol=0, atol=1e-12):
        scale = 1.0
        C = Di.astype(np.int64)
    else:
        scale = 1e6
        C = np.rint(D * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(C[i, j]) * v for (i, j), v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.relative_gap_limit = 0.0
    solver.parameters.absolute_gap_limit = 0.0
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        raise RuntimeError("could not prove optimality")
    best = float(solver.ObjectiveValue()) / scale
    if len(_CACHE) > 32:
        _CACHE.clear()
    _CACHE[key] = best
    return best


def is_solution(problem, solution):
    try:
        D = np.asarray(problem, dtype=float)
        if D.ndim != 2 or D.shape[0] != D.shape[1] or D.shape[0] < 1 or not np.all(np.isfinite(D)):
            return False
        n = D.shape[0]
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        tour = np.asarray(solution)
        if tour.ndim != 1 or tour.dtype.kind not in "iu" or tour.shape[0] != n + 1:
            return False
        tour = tour.astype(np.int64)
        if tour[0] != tour[-1] or tour.min() < 0 or tour.max() >= n:
            return False
        if len(np.unique(tour[:-1])) != n:
            return False
        length = float(D[tour[:-1], tour[1:]].sum())
        if n == 1:
            return True
        opt = _optimal_length(D)
        return bool(length <= opt + 1e-9 * max(1.0, abs(opt)))
    except Exception:
        return False

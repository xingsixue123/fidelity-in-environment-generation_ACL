"""Validator for tsp: a closed tour [c0, c1, ..., c_{n-1}, c0] visiting every city exactly once whose total length
equals the optimal tour length (computed exactly with CP-SAT's circuit constraint).  The distance matrix may be
asymmetric (the generator draws d[i][j] and d[j][i] independently), so the direction of travel matters.  The tour may
start at any city (it is a cycle); the first and last entries must coincide."""
import hashlib
import numpy as np

_CACHE = {}


def _optimal_cost(D):
    from ortools.sat.python import cp_model
    n = len(D)
    if n <= 1:
        return 0.0
    integral = all(float(D[i][j]) == int(D[i][j]) for i in range(n) for j in range(n))
    scale = 1 if integral else 10 ** 6
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar('') for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(round(float(D[i][j]) * scale)) * v for (i, j), v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 1
    solver.parameters.max_time_in_seconds = 600.0
    st = solver.Solve(model)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return solver.ObjectiveValue() / scale


def is_solution(problem, solution) -> bool:
    try:
        D = np.asarray(problem, dtype=np.float64)
        if D.ndim != 2 or D.shape[0] != D.shape[1]:
            return False
        n = D.shape[0]
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        t = np.asarray(solution)
        if t.ndim != 1 or t.dtype.kind not in 'iuf':
            return False
        if t.dtype.kind == 'f':
            if not np.all(np.isfinite(t)) or np.any(t != np.round(t)):
                return False
        t = t.astype(np.int64)
        if n == 0:
            return False
        if n == 1:
            return bool(len(t) == 2 and t[0] == 0 and t[1] == 0)
        if len(t) != n + 1 or t[0] != t[-1]:
            return False
        if t.min() < 0 or t.max() >= n:
            return False
        if len(np.unique(t[:-1])) != n:
            return False
        cost = float(np.sum(D[t[:-1], t[1:]]))
        key = hashlib.sha1(D.tobytes() + str(D.shape).encode()).hexdigest()
        if key not in _CACHE:
            if len(_CACHE) > 64:
                _CACHE.clear()
            _CACHE[key] = _optimal_cost(D)
        opt = _CACHE[key]
        if opt is None:
            return False
        integral = bool(np.all(D == np.round(D)))
        tol = 0.5 if integral else 1e-6 * max(1.0, abs(opt))
        return bool(cost <= opt + tol)
    except Exception:
        return False

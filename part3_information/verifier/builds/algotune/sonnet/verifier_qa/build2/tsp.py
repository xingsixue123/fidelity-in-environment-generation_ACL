"""Validator for the tsp task (numpy + ortools CP-SAT reference).

tour: list of exactly n + 1 integer city indices (integral floats are rejected) starting and ending at city 0 with
every other city exactly once; every traversed distance must be positive; the tour cost must not exceed the optimum,
which is computed here with CP-SAT (AddCircuit).  If the optimum cannot be proven, the answer is rejected.
"""
import warnings

import numpy as np


def _optimum(D):
    """Optimal tour cost (float) via CP-SAT, or None."""
    from ortools.sat.python import cp_model
    n = D.shape[0]
    integral = bool(np.all(D == np.round(D)))
    scale = 1.0 if integral else 1e6
    Di = np.rint(D * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar('x_%d_%d' % (i, j)) for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
    model.Minimize(sum(int(Di[i, j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue()) / scale


def _check(problem, solution):
    D = np.array(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1] or D.shape[0] < 1 or not np.all(np.isfinite(D)):
        return False
    n = D.shape[0]
    if not (isinstance(solution, (list, tuple)) or type(solution) is np.ndarray):
        return False
    t = np.asarray(solution)
    if t.ndim != 1 or t.dtype.kind not in 'iu' or len(t) != n + 1:
        return False
    t = t.astype(np.int64)
    if t[0] != 0 or t[-1] != 0:
        return False
    if n == 1:
        return True
    if not np.array_equal(np.sort(t[:-1]), np.arange(n)):
        return False
    steps = D[t[:-1], t[1:]]
    if np.any(steps <= 0):
        return False
    cost = float(np.sum(steps))
    opt = _optimum(D)
    if opt is None:
        return False
    return cost <= opt + 1e-9 * max(1.0, abs(opt))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

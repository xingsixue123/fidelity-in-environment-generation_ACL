"""Self-contained validator for tsp."""
from ortools.sat.python import cp_model
import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def is_solution(problem, solution) -> bool:
    try:
        D = _real(problem)
        n = len(D)
        tour = _indices(solution, (n + 1,))
        if np.any(tour < 0) or np.any(tour >= n) or tour[0] != tour[-1] or len(np.unique(tour[:-1])) != n:
            return False
        if n <= 1:
            return True
        cost = sum(int(D[u, v]) for u, v in zip(tour[:-1], tour[1:]))
        model = cp_model.CpModel()
        arcs = [(i, j, model.NewBoolVar('')) for i in range(n) for j in range(n) if i != j]
        model.AddCircuit(arcs)
        model.Add(sum(int(D[i, j]) * var for i, j, var in arcs) <= cost - 1)
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        return bool(solver.Solve(model) == cp_model.INFEASIBLE)
    except Exception:
        return False

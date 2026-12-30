"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


from ortools.sat.python import cp_model


def _check(problem, solution):
    D = np.asarray(problem)
    n = len(D)
    path = _ints(solution, (n+1,))
    if path[0] != path[-1] or not np.array_equal(np.sort(path[:-1]), np.arange(n)):
        return False
    cost = int(sum(int(D[a, b]) for a, b in zip(path[:-1], path[1:])))
    model = cp_model.CpModel()
    arcs = [(i, j, model.new_bool_var(f'e{i}_{j}')) for i in range(n) for j in range(n) if i != j]
    model.add_circuit(arcs)
    model.add(sum(int(D[i, j]) * x for i, j, x in arcs) < cost)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    return solver.solve(model) == cp_model.INFEASIBLE

"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distance = _array(problem)
        n = len(distance)
        path = _indices(solution, (n + 1,))
        if path[-1] != path[0] or np.any(path < 0) or np.any(path >= n) or len(np.unique(path[:-1])) != n:
            return False
        value = sum(int(distance[path[i], path[i+1]]) for i in range(n))
        if n <= 1:
            return True
        model = cp_model.CpModel()
        arcs = [(i, j, model.NewBoolVar(f"e_{i}_{j}")) for i in range(n) for j in range(n) if i != j]
        model.AddCircuit(arcs)
        model.Add(sum(int(distance[i, j]) * var for i, j, var in arcs) <= value - 1)
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        status = solver.Solve(model)
        return bool(status == cp_model.INFEASIBLE)
    except Exception:
        return False

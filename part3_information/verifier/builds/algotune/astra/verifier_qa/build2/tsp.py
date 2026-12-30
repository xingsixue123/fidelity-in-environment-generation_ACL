"""Standalone solution validator for tsp."""
import numpy as np


def _data(value, strings=False, none=False, depth=0):
    """Admit materialized builtin data only, without invoking user protocols."""
    if depth > 64:
        raise ValueError("Nested or cyclic data")
    t = type(value)
    if t is np.ndarray:
        if value.dtype.kind in "biufc" or (strings and value.dtype.kind in "US"):
            return value
        if value.dtype.kind == "O":
            return _data(value.tolist(), strings, none, depth + 1)
        raise ValueError("Unsupported array dtype")
    if t in (list, tuple):
        return [_data(v, strings, none, depth + 1) for v in value]
    if t in (bool, int, float, complex):
        return value
    if isinstance(value, np.generic) and t.__module__ == "numpy" and value.dtype.kind in "biufc":
        return value
    if strings and t is str:
        return value
    if none and value is None:
        return value
    raise ValueError("Not materialized numeric data")


def _array(value, shape=None, *, complex_ok=False, finite=True):
    raw = np.asarray(_data(value, strings=complex_ok))
    if not complex_ok and raw.dtype.kind not in "biuf":
        raise ValueError("Expected real numbers")
    a = np.array(raw, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite answer")
    return a


def _ints(value, shape=None, *, integral_floats=False):
    clean = _data(value)
    allowed = "iuf" if integral_floats else "iu"
    def valid_types(v):
        if type(v) is list:
            return all(valid_types(item) for item in v)
        if type(v) is np.ndarray:
            return v.dtype.kind in allowed or v.size == 0
        if type(v) is int or (integral_floats and type(v) is float):
            return True
        return isinstance(v, np.generic) and v.dtype.kind in allowed
    if not valid_types(clean):
        raise ValueError("Expected integer indices, without booleans")
    a = np.asarray(clean)
    if a.size == 0 and type(value) in (list, tuple):
        a = a.astype(np.int64)
    if a.dtype.kind not in ("iuf" if integral_floats else "iu"):
        raise ValueError("Expected integer indices")
    if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(a < -(2**63)) or np.any(a >= 2**63):
        raise ValueError("Index overflow")
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong index shape")
    return a.astype(np.int64)


def _dict(value):
    if type(value) is not dict or any(type(k) is not str for k in value):
        raise ValueError("Expected a plain string-keyed dictionary")
    return value

from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        tour = _ints(solution, (n+1,))
        if tour[0] != 0 or tour[-1] != 0 or not np.array_equal(np.sort(tour[:-1]), np.arange(n)):
            return False
        distances = [problem[int(u)][int(v)] for u, v in zip(tour[:-1], tour[1:])]
        if any(d <= 0 for d in distances):
            return False
        cost = sum(distances)
        model = cp_model.CpModel()
        edges = {(i, j): model.NewBoolVar(f'e_{i}_{j}') for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, var) for (i, j), var in edges.items()])
        model.Minimize(sum(problem[i][j] * var for (i, j), var in edges.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        # Integral distances permit an exact cost comparison without float tolerances.
        optimum = sum(problem[i][j] for (i, j), var in edges.items() if solver.Value(var))
        return bool(cost <= optimum)
    except Exception:
        return False

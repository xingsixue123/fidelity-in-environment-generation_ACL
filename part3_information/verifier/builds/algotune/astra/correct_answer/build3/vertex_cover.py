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

from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        a = _array(problem)
        n = len(a)
        chosen = _indices(solution)
        if chosen.ndim != 1 or len(np.unique(chosen)) != len(chosen) or np.any(chosen < 0) or np.any(chosen >= n):
            return False
        selected = set(chosen.tolist())
        edges = [(i, j) for i in range(n) for j in range(i, n) if a[i, j] != 0]
        if any(i not in selected and j not in selected for i, j in edges):
            return False
        if not len(chosen):
            return True
        with Solver(name="Minicard") as solver:
            solver.append_formula([[i + 1, j + 1] for i, j in edges])
            solver.add_atmost(list(range(1, n + 1)), len(chosen) - 1)
            return bool(not solver.solve())
    except Exception:
        return False

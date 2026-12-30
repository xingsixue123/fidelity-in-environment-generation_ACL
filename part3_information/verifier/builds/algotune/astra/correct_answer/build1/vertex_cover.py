"""Standalone solution validator for vertex_cover."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _indices(value, shape, upper):
    a = _real(value, shape)
    if np.any(a < 0) or np.any(a >= upper) or np.any(a != np.floor(a)):
        raise ValueError("invalid indices")
    return a.astype(np.int64)


from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem)
        n = len(A)
        raw = _real(solution)
        if raw.ndim != 1:
            return False
        vertices = _indices(raw, raw.shape, n)
        if len(np.unique(vertices)) != len(vertices):
            return False
        present = np.zeros(n, dtype=bool)
        present[vertices] = True
        edges = [(i, j) for i in range(n) for j in range(i, n) if A[i, j] or A[j, i]]
        if any(not (present[i] or present[j]) for i, j in edges):
            return False
        if len(vertices) == 0:
            return not edges
        # One UNSAT query proves that no strictly smaller cover exists.
        with Solver(name="Minicard") as sat:
            for i, j in edges:
                sat.add_clause([i+1, j+1])
            sat.add_atmost(list(range(1, n+1)), len(vertices)-1)
            return not sat.solve()
    except Exception:
        return False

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


from pysat.solvers import Solver


def _check(problem, solution):
    A = np.asarray(problem)
    n = len(A)
    ids = _ints(solution)
    if ids.ndim != 1 or len(np.unique(ids)) != len(ids) or np.any(ids < 0) or np.any(ids >= n):
        return False
    if n == 0:
        return len(ids) == 0
    chosen = np.zeros(n, dtype=bool)
    chosen[ids] = True
    u, v = np.nonzero(np.triu(A | A.T))
    if not np.all(chosen[u] | chosen[v]):
        return False
    if len(ids) == 0:
        return True
    # Ask a single SAT question: can any strictly smaller cover exist?
    with Solver(name='minicard') as sat:
        for a, b in zip(u, v):
            sat.add_clause([int(a)+1, int(b)+1])
        sat.add_atmost(list(range(1, n+1)), len(ids)-1)
        return not sat.solve()

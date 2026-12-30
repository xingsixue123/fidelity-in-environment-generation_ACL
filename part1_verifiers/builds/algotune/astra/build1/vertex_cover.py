"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from pysat.solvers import Solver


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        n = len(adjacency)
        cover = _ints(solution, 0, n)
        if cover.ndim != 1 or len(np.unique(cover)) != len(cover):
            return False
        chosen = np.zeros(n, dtype=bool)
        chosen[cover] = True
        clauses = []
        for i in range(n):
            for j in range(i,n):
                if adjacency[i,j] or adjacency[j,i]:
                    if not (chosen[i] or chosen[j]):
                        return False
                    clauses.append([i+1] if i == j else [i+1,j+1])
        if len(cover) == 0:
            return True
        # One UNSAT query certifies that no strictly smaller cover exists.
        with Solver(name="Minicard", bootstrap_with=clauses) as solver:
            solver.add_atmost(list(range(1,n+1)), len(cover)-1)
            return bool(not solver.solve())
    except Exception:
        return False

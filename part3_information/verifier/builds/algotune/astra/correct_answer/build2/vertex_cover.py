"""Self-contained validator for vertex_cover."""
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver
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
        A = _real(problem)
        n = len(A)
        selected = _indices(solution)
        if selected.ndim != 1 or np.any(selected < 0) or np.any(selected >= n) or len(np.unique(selected)) != len(selected):
            return False
        mask = np.zeros(n, dtype=bool)
        mask[selected] = True
        i, j = np.nonzero(np.triu((A != 0) | (A.T != 0)))
        if not np.all(mask[i] | mask[j]):
            return False
        if len(selected) == 0:
            return True
        # A single SAT query certifies that no strictly smaller cover exists.
        clauses = [[int(u) + 1, int(v) + 1] for u, v in zip(i, j)]
        limit = CardEnc.atmost(list(range(1, n + 1)), bound=len(selected) - 1, encoding=EncType.seqcounter)
        with Solver(name='Minicard', bootstrap_with=clauses + limit.clauses) as solver:
            return bool(not solver.solve())
    except Exception:
        return False

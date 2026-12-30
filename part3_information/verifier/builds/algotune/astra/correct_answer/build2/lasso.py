"""Self-contained validator for lasso."""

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
        X, y = _real(problem['X']), _real(problem['y'])
        n, d = X.shape
        w = _real(solution, (d,))
        alpha = 0.1
        r = y - X @ w
        primal = r @ r / (2 * n) + alpha * np.abs(w).sum()
        # A feasible dual point gives a rigorous, coefficient-independent gap.
        corr = np.max(np.abs(X.T @ r), initial=0)
        theta = r * min(1., n * alpha / corr) if corr else r
        dual = (y @ theta - theta @ theta / 2) / n
        # Match sklearn's documented default dual-gap stopping scale.
        tol = 1e-4 * (y @ y / n) + 1e-9
        return bool(np.isfinite(primal) and np.isfinite(dual) and -1e-9 <= primal - dual <= tol)
    except Exception:
        return False

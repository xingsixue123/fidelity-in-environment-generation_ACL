"""Self-contained validator for pca."""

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
        X = _real(problem['X'])
        k = int(problem['n_components'])
        V = _real(solution, (k, X.shape[1]))
        if not _close(V @ V.T, np.eye(k), atol=1e-7):
            return False
        X = X - X.mean(axis=0)
        C = X.T @ X
        eig = np.linalg.eigvalsh(C)
        optimum = np.maximum(eig[-k:], 0).sum() if k else 0.
        captured = np.sum((X @ V.T)**2)
        return bool(np.isfinite(captured) and abs(captured - optimum) <= 1e-7 * max(1., optimum))
    except Exception:
        return False

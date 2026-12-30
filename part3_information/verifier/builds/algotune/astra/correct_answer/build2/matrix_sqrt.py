"""Self-contained validator for matrix_sqrt."""
from scipy.linalg import sqrtm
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


def _complex(value):
    a = np.asarray(value)
    if a.dtype.kind not in 'biufcSUO':
        raise ValueError('Invalid complex matrix')
    if a.dtype.kind == 'O' and not all(isinstance(v, (Real, complex, np.complexfloating, str)) for v in a.flat):
        raise ValueError('Invalid complex entry')
    a = np.asarray(a, dtype=np.complex128)
    if not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = _complex(problem['matrix'])
        X = _complex(solution['sqrtm']['X'])
        if X.shape != A.shape or not _norm_close(X @ X, A):
            return False
        # A residual alone accepts arbitrary sign choices of the square roots.
        expected = np.asarray(sqrtm(A), dtype=np.complex128)
        return _norm_close(X, expected, rtol=2e-6)
    except Exception:
        return False

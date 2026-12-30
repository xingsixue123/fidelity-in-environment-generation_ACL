"""Self-contained validator for kernel_density_estimation."""
from sklearn.neighbors import KernelDensity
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
        X, Q = _real(problem['data_points']), _real(problem['query_points'])
        values = _real(solution['log_density'], (len(Q),), finite=False)
        if np.isnan(values).any() or np.isposinf(values).any():
            return False
        if len(Q) == 0:
            return True
        expected = KernelDensity(kernel=problem['kernel'], bandwidth=float(problem['bandwidth'])).fit(X).score_samples(Q)
        if not np.array_equal(np.isneginf(values), np.isneginf(expected)):
            return False
        finite = np.isfinite(expected)
        return _close(values[finite], expected[finite], rtol=1e-7, atol=1e-7)
    except Exception:
        return False

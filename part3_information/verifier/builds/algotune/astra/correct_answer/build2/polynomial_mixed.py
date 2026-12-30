"""Self-contained validator for polynomial_mixed."""
from scipy.optimize import linear_sum_assignment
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
        coefficients = _real(problem)
        raw = np.asarray(solution)
        if raw.dtype.kind not in 'biufc':
            if raw.dtype.kind != 'O' or not all(isinstance(v, (Real, complex, np.complexfloating)) for v in raw.flat):
                return False
        roots = np.asarray(raw, dtype=np.complex128)
        expected = np.roots(coefficients)
        if roots.shape != expected.shape or not np.isfinite(roots).all():
            return False
        # Enforce order with roundoff allowance in the real part of conjugates.
        for a, b in zip(roots[:-1], roots[1:]):
            tie = 1e-10 * max(1., abs(a), abs(b))
            if a.real < b.real - tie:
                return False
            if a.real <= b.real and abs(a.real - b.real) <= tie and a.imag < b.imag - tie:
                return False
        if len(roots) == 0:
            return True
        # A perfect matching checks multiplicity; residual-only checks do not.
        tolerance = 1e-8 + 1e-6 * np.abs(expected)
        valid = np.abs(roots[:, None] - expected[None, :]) <= tolerance[None, :]
        rows, cols = linear_sum_assignment(~valid)
        return bool(valid[rows, cols].all())
    except Exception:
        return False

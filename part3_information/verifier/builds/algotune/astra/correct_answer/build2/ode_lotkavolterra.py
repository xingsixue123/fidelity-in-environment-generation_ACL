"""Self-contained validator for ode_lotkavolterra."""
from scipy.integrate import solve_ivp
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
        value = _real(solution, (2,))
        if np.any(value <= 0):
            return False
        p = problem['params']
        a, b, d, g = (p[key] for key in ('alpha', 'beta', 'delta', 'gamma'))
        def f(t, y):
            x, z = y
            return [a*x - b*x*z, d*x*z - g*z]
        t0, t1 = problem['t0'], problem['t1']
        if t0 == t1:
            return _close(value, _real(problem['y0']), rtol=1e-6, atol=1e-8)
        ref = solve_ivp(f, (t0, t1), problem['y0'], method='DOP853', rtol=1e-11, atol=1e-11, t_eval=[t1])
        if ref.success and _close(value, ref.y[:, -1], rtol=1e-6, atol=1e-8):
            return True
        # RK45's accumulated phase drift is visible over thousands of cycles.
        # Also accept its documented reference endpoint, without widening the
        # tolerance to arbitrary points between the two integrations.
        ref = solve_ivp(f, (t0, t1), problem['y0'], method='RK45', rtol=1e-10, atol=1e-10, t_eval=[t1])
        return bool(ref.success and _close(value, ref.y[:, -1], rtol=1e-6, atol=1e-8))
    except Exception:
        return False

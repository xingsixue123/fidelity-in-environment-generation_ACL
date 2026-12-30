"""Self-contained validator for ode_stiff_robertson."""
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
        value = _real(solution, (3,))
        y0 = _real(problem['y0'])
        if np.any(value < -1e-12) or abs(value.sum() - y0.sum()) > 1e-8 * max(1., y0.sum()):
            return False
        k1, k2, k3 = problem['k']
        def f(t, y):
            a, b, c = y
            u = -k1*a + k3*b*c
            v = k2*b*b
            return [u, -u-v, v]
        def jac(t, y):
            a, b, c = y
            return [[-k1, k3*c, k3*b], [k1, -2*k2*b-k3*c, -k3*b], [0, 2*k2*b, 0]]
        t0, t1 = problem['t0'], problem['t1']
        if t0 == t1:
            return _close(value, y0, rtol=2e-6, atol=1e-11)
        ref = solve_ivp(f, (t0, t1), y0, method='Radau', jac=jac, rtol=1e-11, atol=1e-9, t_eval=[t1])
        return bool(ref.success and _close(value, ref.y[:, -1], rtol=2e-6, atol=1e-11))
    except Exception:
        return False

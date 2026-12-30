"""Self-contained validator for capacitated_facility_location."""
import cvxpy as cp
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
        f, s, d = (_real(problem[key]) for key in ('fixed_costs', 'capacities', 'demands'))
        n, m = len(f), len(d)
        c = _real(problem['transportation_costs'], (n, m))
        y = _real(solution['facility_status'], (n,))
        x = _real(solution['assignments'], (n, m))
        claimed = float(_real(solution['objective_value'], ()))
        yr, xr = np.rint(y), np.rint(x)
        if not (_close(y, yr, rtol=0, atol=1e-7) and _close(x, xr, rtol=0, atol=1e-7)):
            return False
        if np.any((yr < 0) | (yr > 1)) or np.any((xr < 0) | (xr > 1)):
            return False
        if np.any(xr.sum(axis=0) != 1) or np.any(xr > yr[:, None]):
            return False
        if np.any(xr @ d > s * yr + 1e-7 * np.maximum(1., s)):
            return False
        actual = f @ yr + np.sum(c * xr)
        tol = 1e-7 * max(1., abs(actual))
        if abs(claimed - actual) > tol:
            return False
        # Binary MILP, vectorized to avoid a Python constraint per customer.
        vy = cp.Variable(n, boolean=True)
        vx = cp.Variable((n, m), boolean=True)
        constraints = [cp.sum(vx, axis=0) == 1, vx @ d <= cp.multiply(s, vy), vx <= vy[:, None]]
        model = cp.Problem(cp.Minimize(f @ vy + cp.sum(cp.multiply(c, vx))), constraints)
        model.solve(solver=cp.HIGHS, verbose=False, highs_options={'mip_rel_gap': 1e-9, 'random_seed': 0})
        return bool(model.status == cp.OPTIMAL and np.isfinite(model.value) and abs(actual - model.value) <= tol)
    except Exception:
        return False

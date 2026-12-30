"""Self-contained validator for minimum_volume_ellipsoid."""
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
        P = _real(problem['points'])
        n, d = P.shape
        X = _real(solution['ellipsoid']['X'], (d, d))
        Y = _real(solution['ellipsoid']['Y'], (d,))
        claimed = float(_real(solution['objective_value'], ()))
        if not _norm_close(X, X.T, rtol=1e-7):
            return False
        if np.any(np.linalg.eigvalsh((X + X.T) / 2) <= 0):
            return False
        radii = np.linalg.norm(P @ X.T + Y, axis=1)
        if not np.isfinite(radii).all() or np.any(radii > 1 + 2e-6):
            return False
        sign, logdet = np.linalg.slogdet(X)
        actual = -logdet
        tol = 2e-5 * max(1., abs(actual))
        if sign <= 0 or not np.isfinite(actual) or abs(claimed - actual) > tol:
            return False
        vx = cp.Variable((d, d), symmetric=True)
        vy = cp.Variable(d)
        model = cp.Problem(cp.Minimize(-cp.log_det(vx)), [cp.norm(P @ vx + vy[None, :], axis=1) <= 1])
        model.solve(solver=cp.CLARABEL, verbose=False)
        return bool(model.status in ('optimal', 'optimal_inaccurate') and np.isfinite(model.value)
                    and abs(actual - model.value) <= tol)
    except Exception:
        return False

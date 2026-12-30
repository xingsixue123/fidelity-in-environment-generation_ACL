"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        p = _array(problem["points"])
        n, d = p.shape
        x = _array(solution["ellipsoid"]["X"], (d, d))
        y = _array(solution["ellipsoid"]["Y"], (d,))
        reported = float(_array(solution["objective_value"], ()))
        if not _close(x, x.T, rtol=1e-7, atol=1e-9) or np.any(np.linalg.eigvalsh(x) <= 0):
            return False
        radii = np.linalg.norm(p @ x.T + y, axis=1)
        if np.any(~np.isfinite(radii)) or np.any(radii > 1 + 1e-5):
            return False
        actual = -np.linalg.slogdet(x)[1]
        if abs(reported - actual) > 1e-7 + 1e-6 * max(1.0, abs(actual)):
            return False
        vx, vy = cp.Variable((d, d), symmetric=True), cp.Variable(d)
        model = cp.Problem(cp.Minimize(-cp.log_det(vx)), [cp.norm(p @ vx + vy[None, :], axis=1) <= 1])
        model.solve(solver=cp.CLARABEL, verbose=False)
        return bool(model.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) and np.isfinite(model.value)
                    and abs(actual - model.value) <= 2e-5 * max(1.0, d, abs(model.value)))
    except Exception:
        return False

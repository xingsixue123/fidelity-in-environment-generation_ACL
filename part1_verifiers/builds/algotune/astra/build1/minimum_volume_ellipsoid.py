"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        points = _real(problem["points"])
        n,d = points.shape
        x = _real(solution["ellipsoid"]["X"])
        y = _real(solution["ellipsoid"]["Y"])
        reported = _real(solution["objective_value"])
        if x.shape != (d,d) or y.shape != (d,) or reported.shape != ():
            return False
        if not _norm_close(x,x.T,rtol=1e-7):
            return False
        symmetric = (x+x.T)/2
        chol = np.linalg.cholesky(symmetric)
        actual = float(-2*np.log(np.diag(chol)).sum())
        if np.any(np.linalg.norm(points @ x.T+y,axis=1) > 1+2e-6):
            return False
        if abs(float(reported)-actual) > 1e-6*(1+abs(actual)):
            return False
        variable = cp.Variable((d,d), symmetric=True)
        offset = cp.Variable(d)
        constraints = [cp.norm(points @ variable + cp.reshape(offset,(1,d),order="C"),axis=1) <= 1]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) or not np.isfinite(model.value):
            return False
        return bool(abs(actual-model.value) <= 1e-5*(1+abs(model.value)))
    except Exception:
        return False

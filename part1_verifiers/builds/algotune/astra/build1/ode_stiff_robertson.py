"""Numerical solution validator; see DECISIONS.md for conventions."""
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

from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        actual = _real(solution)
        if actual.shape != (3,) or np.any(actual < -1e-12):
            return False
        if abs(float(actual.sum()) - sum(problem["y0"])) > 1e-7:
            return False
        k1, k2, k3 = problem["k"]
        def rhs(t, z):
            a, b, c = z
            f0 = -k1*a+k3*b*c
            f2 = k2*b*b
            return [f0, -f0-f2, f2]
        def jac(t, z):
            a, b, c = z
            return [[-k1, k3*c, k3*b], [k1, -2*k2*b-k3*c, -k3*b], [0., 2*k2*b, 0.]]
        t0, t1 = problem["t0"], problem["t1"]
        if t0 == t1:
            expected = np.asarray(problem["y0"], dtype=float)
        else:
            result = solve_ivp(rhs, (t0, t1), problem["y0"], method="Radau", jac=jac, rtol=1e-9, atol=[1e-11,1e-14,1e-11])
            if not result.success or result.t[-1] != t1:
                return False
            expected = result.y[:, -1]
        return _near(actual, expected, rtol=2e-5, atol=np.array([1e-9,1e-12,1e-9]))
    except Exception:
        return False

"""Standalone solution validator for ode_lotkavolterra."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        got = _real(solution, (2,))
        if np.any(got <= 0):
            return False
        p = problem["params"]
        a, b, d, g = p["alpha"], p["beta"], p["delta"], p["gamma"]
        def f(t, z):
            x, y = z
            return [x * (a - b*y), y * (d*x - g)]
        t0, t1 = problem["t0"], problem["t1"]
        if t0 == t1:
            target = np.asarray(problem["y0"], dtype=float)
        else:
            ref = solve_ivp(f, (t0, t1), problem["y0"], method="DOP853",
                            rtol=1e-11, atol=1e-12, t_eval=[t1])
            if not ref.success:
                return False
            target = ref.y[:, -1]
        return _close(got, target, rtol=1e-6, atol=1e-8)
    except Exception:
        return False

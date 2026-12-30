"""Standalone solution validator for ode_stiff_robertson."""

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
        got = _real(solution, (3,))
        if np.any(got < -1e-12):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        if abs(got.sum() - y0.sum()) > 1e-8 * max(1.0, abs(y0.sum())):
            return False
        k1, k2, k3 = problem["k"]
        def f(t, y):
            a = k1*y[0] - k3*y[1]*y[2]
            b = k2*y[1]*y[1]
            return [-a, a-b, b]
        def jac(t, y):
            return [[-k1, k3*y[2], k3*y[1]],
                    [k1, -2*k2*y[1]-k3*y[2], -k3*y[1]], [0, 2*k2*y[1], 0]]
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        if t0 == t1:
            target = y0
        else:
            ref = solve_ivp(f, (t0, t1), y0, method="LSODA", jac=jac,
                            rtol=1e-10, atol=1e-12, t_eval=[t1])
            if not ref.success:
                return False
            target = ref.y[:, -1]
        return _close(got, target, rtol=1e-6, atol=1e-10)
    except Exception:
        return False

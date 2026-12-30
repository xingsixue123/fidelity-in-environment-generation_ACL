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

from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y = _array(solution, (2,))
        if np.any(y <= 0):
            return False
        p = problem["params"]
        a, b, d, g = (float(p[key]) for key in ("alpha", "beta", "delta", "gamma"))
        def rhs(t, z):
            return [a*z[0] - b*z[0]*z[1], d*z[0]*z[1] - g*z[1]]
        if problem["t0"] == problem["t1"]:
            return _close(y, _array(problem["y0"]))
        result = solve_ivp(rhs, (problem["t0"], problem["t1"]), problem["y0"],
                           method="DOP853", rtol=1e-11, atol=1e-11, t_eval=[problem["t1"]])
        if not result.success:
            return False
        expected = result.y[:, -1]
        if _close(y, expected, rtol=1e-6, atol=1e-8):
            return True
        # Long integrations accumulate phase error even at the reference's
        # 1e-10 integration tolerances. Estimate that error by refinement.
        coarse = solve_ivp(rhs, (problem["t0"], problem["t1"]), problem["y0"],
                           method="DOP853", rtol=1e-10, atol=1e-10, t_eval=[problem["t1"]])
        if not coarse.success:
            return False
        allowance = 1e-8 + 1e-6 * np.abs(expected) + 2 * np.abs(coarse.y[:, -1] - expected)
        return bool(np.all(np.isfinite(allowance)) and np.all(np.abs(y - expected) <= allowance))
    except Exception:
        return False

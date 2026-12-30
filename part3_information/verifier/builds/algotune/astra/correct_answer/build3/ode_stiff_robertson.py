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
        y = _array(solution, (3,))
        if np.any(y < 0) or abs(y.sum() - sum(problem["y0"])) > 1e-7:
            return False
        k1, k2, k3 = problem["k"]
        def rhs(t, z):
            a = k1*z[0] - k3*z[1]*z[2]
            b = k2*z[1]*z[1]
            return [-a, a-b, b]
        def jac(t, z):
            return [[-k1, k3*z[2], k3*z[1]],
                    [k1, -2*k2*z[1]-k3*z[2], -k3*z[1]], [0, 2*k2*z[1], 0]]
        if problem["t0"] == problem["t1"]:
            return _close(y, _array(problem["y0"]), rtol=1e-6, atol=1e-11)
        result = solve_ivp(rhs, (problem["t0"], problem["t1"]), problem["y0"],
                           method="Radau", jac=jac, rtol=1e-10, atol=1e-12, t_eval=[problem["t1"]])
        return bool(result.success and _close(y, result.y[:, -1], rtol=1e-6, atol=1e-11))
    except Exception:
        return False

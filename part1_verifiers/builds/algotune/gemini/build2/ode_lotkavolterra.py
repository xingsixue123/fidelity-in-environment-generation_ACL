import math
import numpy as np
from scipy.integrate import solve_ivp


def _parse_real_1d(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        vals = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, float, np.integer, np.floating)):
                return None
            vals.append(float(item))
        arr = np.array(vals, dtype=np.float64)
    else:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        for key in ("t0", "t1", "y0", "params"):
            if key not in problem:
                return False
        params = problem["params"]
        if not isinstance(params, dict):
            return False
        for key in ("alpha", "beta", "delta", "gamma"):
            if key not in params:
                return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=np.float64)
        alpha = float(params["alpha"])
        beta = float(params["beta"])
        delta = float(params["delta"])
        gamma = float(params["gamma"])

        if y0.ndim != 1 or y0.shape[0] != 2 or not np.all(np.isfinite(y0)):
            return False
        if not all(math.isfinite(v) for v in (t0, t1, alpha, beta, delta, gamma)):
            return False

        sol = _parse_real_1d(solution, 2)
        if sol is None:
            return False

        # Biological positivity requirement
        for i in range(2):
            if y0[i] > 0.0 and sol[i] <= 0.0:
                return False
            if y0[i] == 0.0 and sol[i] < -1e-12:
                return False

        if t0 == t1:
            y_ref = y0
        else:
            def lotka_volterra(t, y):
                x, pred = y[0], y[1]
                return [alpha * x - beta * x * pred, delta * x * pred - gamma * pred]

            ivp = solve_ivp(lotka_volterra, [t0, t1], y0, method="DOP853", rtol=1e-12, atol=1e-12)
            if not ivp.success:
                ivp = solve_ivp(lotka_volterra, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
            if not ivp.success:
                return False
            y_ref = ivp.y[:, -1]

        return bool(np.allclose(sol, y_ref, rtol=1e-4, atol=1e-7))
    except Exception:
        return False

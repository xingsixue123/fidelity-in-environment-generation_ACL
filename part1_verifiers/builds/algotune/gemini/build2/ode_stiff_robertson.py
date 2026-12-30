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
        for key in ("t0", "t1", "y0", "k"):
            if key not in problem:
                return False

        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=np.float64)
        k_arr = np.asarray(problem["k"], dtype=np.float64)

        if y0.ndim != 1 or y0.shape[0] != 3 or not np.all(np.isfinite(y0)):
            return False
        if k_arr.ndim != 1 or k_arr.shape[0] != 3 or not np.all(np.isfinite(k_arr)):
            return False
        if not (math.isfinite(t0) and math.isfinite(t1)):
            return False

        k1, k2, k3 = float(k_arr[0]), float(k_arr[1]), float(k_arr[2])

        sol = _parse_real_1d(solution, 3)
        if sol is None:
            return False

        if np.all(y0 >= 0.0) and np.all(k_arr >= 0.0) and np.any(sol < -1e-12):
            return False

        if t0 == t1:
            y_ref = y0
        else:
            def rober(t, y):
                y1, y2, y3 = y[0], y[1], y[2]
                return [
                    -k1 * y1 + k3 * y2 * y3,
                    k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
                    k2 * y2 * y2,
                ]

            def rober_jac(t, y):
                y2, y3 = y[1], y[2]
                return [
                    [-k1, k3 * y3, k3 * y2],
                    [k1, -2.0 * k2 * y2 - k3 * y3, -k3 * y2],
                    [0.0, 2.0 * k2 * y2, 0.0],
                ]

            ivp = solve_ivp(rober, [t0, t1], y0, method="Radau", jac=rober_jac, rtol=1e-9, atol=1e-11)
            if not ivp.success:
                ivp = solve_ivp(rober, [t0, t1], y0, method="BDF", jac=rober_jac, rtol=1e-9, atol=1e-11)
            if not ivp.success:
                return False
            y_ref = ivp.y[:, -1]

        # Tight atol=1e-12 ensures the tiny intermediate species y2 (~1e-8..1e-5) cannot be zeroed out
        return bool(np.allclose(sol, y_ref, rtol=1e-5, atol=1e-12))
    except Exception:
        return False

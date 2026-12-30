import numpy as np

_RTOL = 2e-5     # relative tolerance per component (the owner accepts RK45 with rtol=1e-8, whose error is up to ~6e-6)
_ATOL = 1e-8


def _true_final_state(problem):
    from scipy.integrate import solve_ivp
    y0 = np.asarray(problem["y0"], dtype=np.float64).reshape(-1)
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    p = problem["params"]
    a, b, d, g = float(p["alpha"]), float(p["beta"]), float(p["delta"]), float(p["gamma"])

    def f(t, y):
        return [a * y[0] - b * y[0] * y[1], d * y[0] * y[1] - g * y[1]]

    if t1 == t0:
        return y0
    for method, rt, at in (("DOP853", 1e-12, 1e-14), ("DOP853", 1e-10, 1e-12), ("Radau", 1e-10, 1e-12), ("LSODA", 1e-10, 1e-12)):
        try:
            sol = solve_ivp(f, [t0, t1], y0, method=method, rtol=rt, atol=at)
            if sol.success and np.all(np.isfinite(sol.y[:, -1])):
                return sol.y[:, -1]
        except Exception:
            continue
    return None


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        arr = np.asarray(solution)
        if arr.dtype.kind not in "iuf" or arr.shape != (2,):
            return False
        s = arr.astype(np.float64)
        if not np.all(np.isfinite(s)):
            return False
        # populations must stay positive
        if np.any(s <= 0.0):
            return False
        ref = _true_final_state(problem)
        if ref is None:
            return False
        return bool(np.all(np.abs(s - ref) <= _ATOL + _RTOL * np.abs(ref)))
    except Exception:
        return False

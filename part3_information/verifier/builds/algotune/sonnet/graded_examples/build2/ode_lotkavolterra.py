import numpy as np

_RTOL = 1e-5
_ATOL = 1e-8


def _truth(problem):
    from scipy.integrate import solve_ivp
    p = problem["params"]
    a, b, d, g = float(p["alpha"]), float(p["beta"]), float(p["delta"]), float(p["gamma"])

    def f(t, y):
        x, z = y
        return [a * x - b * x * z, d * x * z - g * z]

    t0, t1 = float(problem["t0"]), float(problem["t1"])
    y0 = np.asarray(problem["y0"], dtype=float)
    sol = solve_ivp(f, [t0, t1], y0, method="DOP853", rtol=1e-13, atol=1e-13)
    if not sol.success:
        raise RuntimeError("reference integration failed")
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "fiu" or a.shape != (2,):
            return False
        y = a.astype(float)
        if not np.all(np.isfinite(y)):
            return False
        # populations must stay positive
        if not np.all(y > 0):
            return False
        ref = _truth(problem)
        return bool(np.all(np.abs(y - ref) <= _ATOL + _RTOL * np.abs(ref)))
    except Exception:
        return False

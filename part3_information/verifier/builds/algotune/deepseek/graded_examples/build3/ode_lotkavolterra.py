import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.array(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    params = problem["params"]
    alpha = float(params["alpha"])
    beta = float(params["beta"])
    delta = float(params["delta"])
    gamma = float(params["gamma"])

    def f(t, y):
        x, z = y
        return np.array([alpha * x - beta * x * z, delta * x * z - gamma * z])

    sol = solve_ivp(f, [t0, t1], y0, method="RK45", rtol=1e-10, atol=1e-10)
    if not sol.success:
        raise RuntimeError("reference solve failed")
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        v = np.asarray(solution, dtype=float)
        if v.shape != (2,) or not np.all(np.isfinite(v)):
            return False
        if np.any(v < -1e-8):
            return False
        ref = _reference(problem)
        if not np.all(np.isfinite(ref)):
            return False
        diff = np.abs(v - ref)
        tol = 1e-4 * np.abs(ref) + 1e-6
        return bool(np.all(diff <= tol))
    except Exception:
        return False

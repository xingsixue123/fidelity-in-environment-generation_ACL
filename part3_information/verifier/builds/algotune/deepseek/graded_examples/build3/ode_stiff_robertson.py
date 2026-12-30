import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.array(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k = tuple(float(x) for x in problem["k"])
    k1, k2, k3 = k

    def f(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    sol = solve_ivp(f, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9)
    if not sol.success:
        raise RuntimeError("reference solve failed")
    return sol.y[:, -1]


def is_solution(problem, solution) -> bool:
    try:
        v = np.asarray(solution, dtype=float)
        if v.shape != (3,) or not np.all(np.isfinite(v)):
            return False
        if np.any(v < -1e-9):
            return False
        ref = _reference(problem)
        if not np.all(np.isfinite(ref)):
            return False
        diff = np.abs(v - ref)
        tol = 1e-4 * np.abs(ref) + 1e-9
        return bool(np.all(diff <= tol))
    except Exception:
        return False

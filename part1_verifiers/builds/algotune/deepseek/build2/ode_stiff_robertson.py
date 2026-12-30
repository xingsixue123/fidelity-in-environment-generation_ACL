import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem):
    y0 = np.asarray(problem["y0"], dtype=float)
    t0 = float(problem["t0"])
    t1 = float(problem["t1"])
    k = tuple(float(v) for v in problem["k"])

    def rhs(t, y):
        y1, y2, y3 = y
        k1, k2, k3 = k
        return np.array([
            -k1 * y1 + k3 * y2 * y3,
            k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
            k2 * y2 * y2,
        ])

    sol = solve_ivp(rhs, [t0, t1], y0, method="Radau", rtol=1e-11, atol=1e-9,
                    t_eval=None, dense_output=False)
    if not sol.success:
        return None
    return np.asarray(sol.y[:, -1], dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        if y0.shape != (3,) or not np.all(np.isfinite(y0)):
            return False
        value = np.asarray(solution, dtype=float)
        if value.shape != (3,) or not np.all(np.isfinite(value)):
            return False
        if np.any(value < -1e-12):
            return False
        if abs(float(np.sum(value)) - float(np.sum(y0))) > 1e-7 * max(1.0, abs(float(np.sum(y0)))):
            return False
        reference = _reference(problem)
        if reference is None:
            return False
        tolerance = 1e-5 * np.maximum(1.0, np.abs(reference)) + 1e-10
        return bool(np.all(np.abs(value - reference) <= tolerance))
    except Exception:
        return False

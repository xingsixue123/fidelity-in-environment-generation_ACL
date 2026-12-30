import numpy as np
from scipy.integrate import solve_ivp


def solve_reference(problem, method, rtol, atol):
    y0 = np.asarray(problem["y0"], dtype=float)
    k1, k2, k3 = map(float, problem["k"])
    def rhs(t, y):
        y1, y2, y3 = y
        return [-k1 * y1 + k3 * y2 * y3,
                k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3,
                k2 * y2 * y2]
    result = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])), y0, method=method, rtol=rtol, atol=atol)
    if not result.success:
        raise RuntimeError("reference failed")
    return result.y[:, -1]


def is_solution(problem, solution):
    try:
        if not isinstance(solution, list) or len(solution) != 3:
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (3,) or not np.all(np.isfinite(answer)) or np.any(answer < -1e-10) or abs(float(answer.sum()) - float(np.sum(problem["y0"]))) > 5e-6:
            return False
        first = solve_reference(problem, "Radau", 1e-11, 1e-9)
        second = solve_reference(problem, "BDF", 5e-10, 1e-9)
        if np.all(np.abs(first - second) <= 5e-6 + 5e-9):
            rtol, atol = 3e-6, 3e-9
        else:
            rtol, atol = 1e-5, 1e-8
        return bool(np.all(np.abs(answer - first) <= atol + rtol * np.abs(first)))
    except Exception:
        return False

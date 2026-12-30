import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution):
    try:
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != 3:
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        if y0.shape != (3,):
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (3,) or not np.isfinite(answer).all() or np.any(answer < -1e-10):
            return False
        if abs(float(np.sum(answer)) - float(np.sum(y0))) > 5e-6:
            return False
        k1, k2, k3 = problem["k"]
        def rhs(t, state):
            y1, y2, y3 = state
            return [-k1 * y1 + k3 * y2 * y3,
                    k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                    k2 * y2 ** 2]
        radau = solve_ivp(rhs, (problem["t0"], problem["t1"]), y0, method="Radau", rtol=1e-11, atol=1e-9)
        bdf = solve_ivp(rhs, (problem["t0"], problem["t1"]), y0, method="BDF", rtol=5e-10, atol=1e-9)
        if not radau.success or not bdf.success:
            return False
        references = [radau.y[:, -1], bdf.y[:, -1]]
        if np.all(np.abs(references[0] - references[1]) <= 5e-9 + 5e-6 * np.abs(references[0])):
            rtol, atol = 3e-6, 3e-9
        else:
            rtol, atol = 1e-5, 1e-8
        return all(bool(np.all(np.abs(answer - ref) <= atol + rtol * np.abs(ref))) for ref in references)
    except Exception:
        return False

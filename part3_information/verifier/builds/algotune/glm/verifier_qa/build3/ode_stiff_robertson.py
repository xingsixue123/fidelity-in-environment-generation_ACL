import numbers

import numpy as np
from scipy.integrate import solve_ivp


def _reference(problem, method, rtol, atol):
    rates = tuple(float(value) for value in problem["k"])

    def rhs(t, state):
        y1, y2, y3 = state
        k1, k2, k3 = rates
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])
    return solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])), np.asarray(problem["y0"], dtype=float), method=method, rtol=rtol, atol=atol)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) or len(solution) != 3:
            return False
        if not all((isinstance(value, numbers.Real) or isinstance(value, np.number)) and not isinstance(value, bool) for value in solution):
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != (3,) or not np.all(np.isfinite(answer)) or np.any(answer < -1e-10):
            return False
        if abs(float(np.sum(answer)) - float(np.sum(problem["y0"]))) > 5e-6:
            return False
        radau = _reference(problem, "Radau", 1e-11, 1e-9)
        bdf = _reference(problem, "BDF", 5e-10, 1e-9)
        if not radau.success or not bdf.success:
            return False
        first = radau.y[:, -1]
        second = bdf.y[:, -1]
        if np.all(np.abs(first - second) <= 5e-6 * np.abs(first) + 5e-9):
            rtol, atol = 3e-6, 3e-9
        else:
            rtol, atol = 1e-5, 1e-8
        for reference in (first, second):
            if not np.all(np.abs(answer - reference) <= atol + rtol * np.abs(reference)):
                return False
        return True
    except Exception:
        return False

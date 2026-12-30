import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem["y0"], dtype=float)
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        answer = np.asarray(solution, dtype=float)
        if answer.shape != y0.shape or not np.all(np.isfinite(answer)):
            return False
        if np.any(answer < -1e-10) or abs(float(np.sum(answer) - np.sum(y0))) > 5e-6:
            return False
        k1, k2, k3 = problem["k"]

        def dynamics(_, state):
            y1, y2, y3 = state
            return np.array([
                -k1 * y1 + k3 * y2 * y3,
                k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                k2 * y2 ** 2,
            ])

        interval = [float(problem["t0"]), float(problem["t1"])]
        radau = solve_ivp(dynamics, interval, y0, method="Radau", rtol=1e-11, atol=1e-9)
        bdf = solve_ivp(dynamics, interval, y0, method="BDF", rtol=5e-10, atol=1e-9)
        if not radau.success or not bdf.success:
            return False
        first = radau.y[:, -1]
        second = bdf.y[:, -1]
        agree = np.allclose(first, second, rtol=5e-6, atol=5e-9)
        rtol, atol = (3e-6, 3e-9) if agree else (1e-5, 1e-8)
        return bool(np.allclose(answer, first, rtol=rtol, atol=atol) and np.allclose(answer, second, rtol=rtol, atol=atol))
    except Exception:
        return False

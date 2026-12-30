import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        y0 = np.asarray(problem["y0"], dtype=float)
        rates = np.asarray(problem["k"], dtype=float)
        t0, t1 = float(problem["t0"]), float(problem["t1"])
        if y0.shape != (3,) or rates.shape != (3,) or not np.all(np.isfinite(y0)) or not np.all(np.isfinite(rates)) or t1 < t0:
            return False
        values = np.asarray(solution, dtype=float)
        if values.shape != (3,) or not np.all(np.isfinite(values)) or np.any(values < -1e-9):
            return False
        if abs(float(np.sum(values)) - float(np.sum(y0))) > 1e-5 * max(1.0, abs(float(np.sum(y0)))):
            return False
        k1, k2, k3 = rates

        def derivative(_time, state):
            y1, y2, y3 = state
            return [-k1 * y1 + k3 * y2 * y3, k1 * y1 - k2 * y2 * y2 - k3 * y2 * y3, k2 * y2 * y2]

        def jacobian(_time, state):
            y1, y2, y3 = state
            return [
                [-k1, k3 * y3, k3 * y2],
                [k1, -2.0 * k2 * y2 - k3 * y3, -k3 * y2],
                [0.0, 2.0 * k2 * y2, 0.0],
            ]

        reference = solve_ivp(derivative, (t0, t1), y0, method="BDF", jac=jacobian, rtol=1e-9, atol=1e-11, t_eval=[t1])
        if not reference.success:
            reference = solve_ivp(derivative, (t0, t1), y0, method="Radau", jac=jacobian, rtol=1e-9, atol=1e-11, t_eval=[t1])
        if not reference.success:
            return False
        expected = reference.y[:, -1]
        return bool(np.allclose(values, expected, rtol=1e-4, atol=1e-8))
    except Exception:
        return False

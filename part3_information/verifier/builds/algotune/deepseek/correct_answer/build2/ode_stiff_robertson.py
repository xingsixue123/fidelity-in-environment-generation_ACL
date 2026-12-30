import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        t0 = float(problem["t0"])
        t1 = float(problem["t1"])
        y0 = np.asarray(problem["y0"], dtype=float).reshape(-1)
        k = np.asarray(problem["k"], dtype=float).reshape(-1)
        if y0.size != 3 or k.size != 3:
            return False
        k1, k2, k3 = float(k[0]), float(k[1]), float(k[2])

        values = np.asarray(solution, dtype=float).reshape(-1)
        if values.size != 3 or not np.all(np.isfinite(values)):
            return False
        mass = float(np.sum(y0))
        if np.any(values < -1e-9 * max(1.0, mass)):
            return False
        if abs(float(np.sum(values)) - mass) > 1e-5 * max(1.0, abs(mass)):
            return False

        def rhs(t, y):
            return np.array(
                [
                    -k1 * y[0] + k3 * y[1] * y[2],
                    k1 * y[0] - k2 * y[1] * y[1] - k3 * y[1] * y[2],
                    k2 * y[1] * y[1],
                ]
            )

        if t0 == t1:
            reference = y0
        else:
            solution_ivp = solve_ivp(
                rhs,
                [t0, t1],
                y0,
                method="Radau",
                rtol=1e-10,
                atol=1e-12,
                t_eval=[t1],
            )
            if not solution_ivp.success:
                return False
            reference = solution_ivp.y[:, -1]

        return bool(np.all(np.abs(values - reference) <= 1e-4 * np.abs(reference) + 1e-9))
    except Exception:
        return False

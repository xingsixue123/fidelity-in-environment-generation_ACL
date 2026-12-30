import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        values = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        rates = np.asarray(problem["k"], dtype=float)
        if values.shape != (3,) or initial.shape != (3,) or rates.shape != (3,):
            return False
        if not np.all(np.isfinite(values)) or np.any(values < -1e-10):
            return False

        def dynamics(_, state):
            y1, y2, y3 = state
            k1, k2, k3 = rates
            return [
                -k1 * y1 + k3 * y2 * y3,
                k1 * y1 - k2 * y2**2 - k3 * y2 * y3,
                k2 * y2**2,
            ]

        result = solve_ivp(
            dynamics,
            (float(problem["t0"]), float(problem["t1"])),
            initial,
            method="Radau",
            rtol=1e-11,
            atol=1e-9,
        )
        if not result.success:
            return False
        return bool(np.allclose(values, result.y[:, -1], rtol=1e-6, atol=1e-8))
    except BaseException:
        return False

import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        actual = np.asarray(solution, dtype=float)
        if actual.shape != (3,) or not np.all(np.isfinite(actual)) or np.any(actual < -1e-8):
            return False
        k1, k2, k3 = (float(value) for value in problem["k"])

        def rhs(t, y):
            return [-k1 * y[0] + k3 * y[1] * y[2],
                    k1 * y[0] - k2 * y[1] ** 2 - k3 * y[1] * y[2],
                    k2 * y[1] ** 2]

        result = solve_ivp(rhs, (float(problem["t0"]), float(problem["t1"])),
                           np.asarray(problem["y0"], dtype=float), method="Radau",
                           rtol=1e-11, atol=1e-10, t_eval=[float(problem["t1"])])
        if not result.success:
            return False
        expected = result.y[:, -1]
        return bool(np.allclose(actual, expected, rtol=3e-5, atol=2e-9))
    except Exception:
        return False

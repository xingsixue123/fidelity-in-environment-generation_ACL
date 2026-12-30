import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        submitted = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        rates = tuple(float(rate) for rate in problem["k"])
        if submitted.shape != (3,) or initial.shape != (3,) or len(rates) != 3 or not np.all(np.isfinite(submitted)):
            return False
        if np.any(submitted < -1e-8):
            return False

        def dynamics(_time, state):
            first, second, third = state
            k1, k2, k3 = rates
            return (
                -k1 * first + k3 * second * third,
                k1 * first - k2 * second**2 - k3 * second * third,
                k2 * second**2,
            )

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
        expected = result.y[:, -1]
        return bool(np.allclose(submitted, expected, rtol=1e-5, atol=2e-8))
    except Exception:
        return False

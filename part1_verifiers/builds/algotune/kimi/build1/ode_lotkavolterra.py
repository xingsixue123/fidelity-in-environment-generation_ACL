import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        submitted = np.asarray(solution, dtype=float)
        initial = np.asarray(problem["y0"], dtype=float)
        if submitted.shape != (2,) or initial.shape != (2,) or not np.all(np.isfinite(submitted)):
            return False
        if np.any(submitted <= 0):
            return False
        parameters = problem["params"]

        def dynamics(_time, state):
            prey, predator = state
            return (
                parameters["alpha"] * prey - parameters["beta"] * prey * predator,
                parameters["delta"] * prey * predator - parameters["gamma"] * predator,
            )

        result = solve_ivp(
            dynamics,
            (float(problem["t0"]), float(problem["t1"])),
            initial,
            method="RK45",
            rtol=1e-10,
            atol=1e-10,
        )
        if not result.success:
            return False
        expected = result.y[:, -1]
        return bool(np.allclose(submitted, expected, rtol=1e-5, atol=1e-7))
    except Exception:
        return False

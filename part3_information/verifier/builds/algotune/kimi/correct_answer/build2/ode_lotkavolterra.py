import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if np.iscomplexobj(solution) or isinstance(solution, (str, bytes)):
            return False
        result = np.asarray(solution, dtype=float)
        if result.shape != (2,) or not np.all(np.isfinite(result)) or np.any(result <= 0.0):
            return False
        parameters = problem["params"]

        def dynamics(_time, state):
            prey, predator = state
            return [
                parameters["alpha"] * prey - parameters["beta"] * prey * predator,
                parameters["delta"] * prey * predator - parameters["gamma"] * predator,
            ]

        integrated = solve_ivp(
            dynamics,
            (float(problem["t0"]), float(problem["t1"])),
            np.asarray(problem["y0"], dtype=float),
            method="DOP853",
            rtol=1e-11,
            atol=1e-12,
        )
        if not integrated.success:
            return False
        expected = integrated.y[:, -1]
        return bool(np.allclose(result, expected, rtol=2e-6, atol=1e-8))
    except Exception:
        return False

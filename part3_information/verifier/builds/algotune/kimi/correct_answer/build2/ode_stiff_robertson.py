import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if np.iscomplexobj(solution) or isinstance(solution, (str, bytes)):
            return False
        result = np.asarray(solution, dtype=float)
        if result.shape != (3,) or not np.all(np.isfinite(result)):
            return False
        if np.any(result < -1e-8):
            return False
        initial = np.asarray(problem["y0"], dtype=float)
        rates = np.asarray(problem["k"], dtype=float)

        def dynamics(_time, state):
            first, second, third = state
            return [
                -rates[0] * first + rates[2] * second * third,
                rates[0] * first - rates[1] * second**2 - rates[2] * second * third,
                rates[1] * second**2,
            ]

        integrated = solve_ivp(
            dynamics,
            (float(problem["t0"]), float(problem["t1"])),
            initial,
            method="Radau",
            rtol=1e-10,
            atol=1e-12,
        )
        if not integrated.success:
            return False
        expected = integrated.y[:, -1]
        if not np.allclose(result, expected, rtol=2e-5, atol=2e-9):
            return False
        mass = float(initial.sum())
        return bool(abs(float(result.sum()) - mass) <= 2e-8 * max(1.0, abs(mass)))
    except Exception:
        return False

import numpy as np
from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) and type(solution) is not np.ndarray:
            return False
        raw = np.asarray(solution)
        initial = np.asarray(problem["y0"], dtype=float)
        if raw.shape != initial.shape or raw.dtype.kind not in "biuf":
            return False
        candidate = np.asarray(raw, dtype=float)
        if not np.all(np.isfinite(candidate)) or np.any(candidate < -1e-10):
            return False
        if abs(float(np.sum(candidate) - np.sum(initial))) > 5e-6:
            return False
        rates = tuple(problem["k"])

        def dynamics(_, state):
            first, second, third = state
            k1, k2, k3 = rates
            return np.asarray([
                -k1 * first + k3 * second * third,
                k1 * first - k2 * second ** 2 - k3 * second * third,
                k2 * second ** 2,
            ])

        interval = [float(problem["t0"]), float(problem["t1"])]
        radau = solve_ivp(dynamics, interval, initial, method="Radau", rtol=1e-11, atol=1e-9)
        bdf = solve_ivp(dynamics, interval, initial, method="BDF", rtol=5e-10, atol=1e-9)
        if not radau.success or not bdf.success:
            return False
        radau_state = radau.y[:, -1]
        bdf_state = bdf.y[:, -1]
        agree = np.allclose(radau_state, bdf_state, rtol=5e-6, atol=5e-9)
        rtol, atol = (3e-6, 3e-9) if agree else (1e-5, 1e-8)
        return bool(np.all(np.abs(candidate - radau_state) <= atol + rtol * np.abs(radau_state)) and np.all(np.abs(candidate - bdf_state) <= atol + rtol * np.abs(bdf_state)))
    except Exception:
        return False

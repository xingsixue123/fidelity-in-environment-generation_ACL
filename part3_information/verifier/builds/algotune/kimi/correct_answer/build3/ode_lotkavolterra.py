import numpy as np
from scipy.integrate import solve_ivp


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        answer = _as_real(solution)
        initial = np.asarray(problem["y0"], dtype=float)
        parameters = problem["params"]
        if answer.shape != (2,) or not np.all(np.isfinite(answer)) or np.any(answer <= 0.0):
            return False
        alpha = float(parameters["alpha"])
        beta = float(parameters["beta"])
        delta = float(parameters["delta"])
        gamma = float(parameters["gamma"])

        def dynamics(time, state):
            prey, predator = state
            return (alpha * prey - beta * prey * predator, delta * prey * predator - gamma * predator)

        result = solve_ivp(dynamics, (float(problem["t0"]), float(problem["t1"])), initial, method="DOP853", rtol=1e-11, atol=1e-11)
        if not result.success:
            return False
        expected = result.y[:, -1]
        return bool(np.allclose(answer, expected, rtol=2e-6, atol=1e-8))
    except Exception:
        return False

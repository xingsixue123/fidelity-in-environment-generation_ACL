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
        rates = tuple(float(value) for value in problem["k"])
        if answer.shape != (3,) or not np.all(np.isfinite(answer)) or np.any(answer < -1e-10):
            return False

        def dynamics(time, state):
            first, second, third = state
            k1, k2, k3 = rates
            return (-k1 * first + k3 * second * third, k1 * first - k2 * second * second - k3 * second * third, k2 * second * second)

        result = solve_ivp(dynamics, (float(problem["t0"]), float(problem["t1"])), initial, method="Radau", rtol=1e-11, atol=1e-9)
        if not result.success:
            return False
        expected = result.y[:, -1]
        return bool(np.allclose(answer, expected, rtol=2e-4, atol=1e-10))
    except Exception:
        return False

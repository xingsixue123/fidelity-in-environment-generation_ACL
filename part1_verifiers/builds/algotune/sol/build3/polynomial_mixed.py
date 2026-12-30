import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if np.asarray(solution).dtype.kind not in 'biufc':
            return False
        out = np.asarray(solution, dtype=complex)
        ref = np.roots(np.asarray(problem, dtype=float))
        if out.shape != ref.shape or not np.isfinite(out).all():
            return False
        tol = 1e-6
        for i in range(len(out) - 1):
            a, b = out[i], out[i + 1]
            if a.real < b.real - tol * max(1, abs(a), abs(b)):
                return False
            if abs(a.real - b.real) <= 1e-12 * max(1, abs(a), abs(b)) and a.imag < b.imag - tol * max(1, abs(a), abs(b)):
                return False
        from scipy.optimize import linear_sum_assignment
        distances = abs(out[:, None] - ref[None, :])
        rows, cols = linear_sum_assignment(distances)
        return bool(np.all(distances[rows, cols] <= tol * np.maximum(1, abs(ref[cols]))))
    except Exception:
        return False

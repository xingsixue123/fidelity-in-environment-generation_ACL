import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        roots = np.asarray(solution, dtype=complex)
        expected = np.roots(problem)
        if roots.shape != expected.shape or not np.isfinite(roots).all():
            return False
        # Match roots as a multiset; nearly coincident real parts can swap order.
        from scipy.optimize import linear_sum_assignment
        error = abs(roots[:, None] - expected[None, :])
        ri, ci = linear_sum_assignment(error)
        if np.any(error[ri, ci] > 1e-6 * np.maximum(1, abs(expected[ci]))):
            return False
        return bool(all(roots[i].real >= roots[i + 1].real - 1e-6
                        for i in range(len(roots) - 1)))
    except BaseException:
        return False

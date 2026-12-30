import numpy as np


def is_solution(problem, solution):
    try:
        coefficients = np.asarray(problem, dtype=float)
        result = np.asarray(solution, dtype=np.complex128)
        expected = np.roots(coefficients)
        expected = expected[np.lexsort((expected.imag, expected.real))][::-1]
        if result.shape != expected.shape or not np.all(np.isfinite(result)):
            return False
        matched = np.zeros(len(expected), dtype=bool)
        for root in result:
            distances = np.abs(expected - root)
            tolerance = 1e-6 * np.maximum(1.0, np.abs(expected))
            candidates = np.flatnonzero(~matched & (distances <= tolerance))
            if not candidates.size:
                return False
            matched[candidates[np.argmin(distances[candidates])]] = True
        return np.all(matched)
    except Exception:
        return False


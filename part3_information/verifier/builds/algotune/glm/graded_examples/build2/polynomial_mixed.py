import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or len(coefficients) < 2 or not np.all(np.isfinite(coefficients)):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        answer = np.asarray([complex(value) for value in solution], dtype=complex)
        reference_roots = np.roots(coefficients)
        if answer.shape != reference_roots.shape or not np.all(np.isfinite(answer)):
            return False
        used = [False] * len(reference_roots)
        scale = max(1.0, float(np.max(np.abs(reference_roots))))
        for root in answer:
            distances = np.array([abs(root - reference) if not used[index] else np.inf for index, reference in enumerate(reference_roots)])
            index = int(np.argmin(distances))
            if distances[index] > 2e-6 * max(1.0, abs(reference_roots[index])):
                return False
            used[index] = True
        keys = [(root.real, root.imag) for root in answer]
        tolerance = 2e-6 * scale
        for first, second in zip(keys, keys[1:]):
            if second[0] > first[0] + tolerance or (abs(second[0] - first[0]) <= tolerance and second[1] > first[1] + tolerance):
                return False
        return True
    except Exception:
        return False

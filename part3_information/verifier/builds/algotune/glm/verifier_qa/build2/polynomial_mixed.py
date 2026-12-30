import contextlib
import numpy as np


def is_solution(problem, solution):
    try:
        coefficients = np.asarray(problem, dtype=float)
        if coefficients.ndim != 1 or coefficients.size < 1 or not np.all(np.isfinite(coefficients)):
            return False
        if not isinstance(solution, list) or len(solution) != coefficients.size - 1:
            return False
        converted = []
        for root in solution:
            if not isinstance(root, (complex, float, int, np.number, str)):
                return False
            try:
                converted.append(np.complex128(root))
            except Exception:
                return False
        answer = np.asarray(converted, dtype=np.complex128)
        if not np.all(np.isfinite(answer)):
            return False
        try:
            from threadpoolctl import threadpool_limits
            limits = threadpool_limits(limits=1)
        except Exception:
            limits = contextlib.nullcontext()
        with limits:
            reference = np.roots(coefficients)
        reference = sorted(reference, key=lambda root: (root.real, root.imag), reverse=True)
        reference = np.asarray(reference)
        return float(np.linalg.norm(answer - reference)) <= 1e-6 * (np.linalg.norm(reference) + 1e-12)
    except Exception:
        return False

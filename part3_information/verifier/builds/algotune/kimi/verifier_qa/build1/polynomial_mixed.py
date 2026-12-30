import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        answer = np.asarray(solution, dtype=complex)
        reference = np.roots(problem)
        reference = np.asarray(sorted(reference, key=lambda z: (z.real, z.imag), reverse=True))
        if answer.ndim != 1 or answer.shape != reference.shape:
            return False
        if not np.all(np.isfinite(answer)):
            return False
        error = float(np.linalg.norm(answer - reference))
        scale = float(np.linalg.norm(reference)) + 1e-12
        return bool(error / scale <= 1e-6)
    except Exception:
        return False

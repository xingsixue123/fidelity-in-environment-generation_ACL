"""Validate the principal branch as well as the square-root equation."""
import numpy as np
from scipy.linalg import sqrtm


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=complex)
        if np.ma.isMaskedArray(solution['sqrtm']['X']) and np.any(np.ma.getmaskarray(solution['sqrtm']['X'])):
            return False
        raw = np.asarray(solution['sqrtm']['X'])
        if raw.shape != a.shape or raw.dtype.kind not in 'iufcUSO':
            return False
        # Complex strings are explicitly allowed by the task's serialization.
        x = np.asarray(raw, dtype=np.complex128)
        if not np.isfinite(x).all():
            return False
        error = np.linalg.norm(x @ x - a)
        if not np.isfinite(error) or error > 1e-6 * max(1.0, np.linalg.norm(a)):
            return False
        reference = np.asarray(sqrtm(a), dtype=np.complex128)
        error = np.linalg.norm(x - reference)
        return bool(np.isfinite(error) and error <= 1e-6 * max(1.0, np.linalg.norm(reference)))
    except Exception:
        return False

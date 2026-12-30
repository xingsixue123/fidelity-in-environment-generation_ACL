import numpy as np
from threadpoolctl import threadpool_limits


def is_solution(problem, solution) -> bool:
    try:
        roots = np.asarray(solution, dtype=complex)
        if roots.shape != (len(problem)-1,) or not np.isfinite(roots).all():
            return False
        with threadpool_limits(limits=1):
            reference = np.roots(problem)
        reference = np.array(sorted(reference, key=lambda z: (z.real, z.imag), reverse=True))
        return np.linalg.norm(roots-reference) / (np.linalg.norm(reference)+1e-12) <= 1e-6
    except Exception:
        return False

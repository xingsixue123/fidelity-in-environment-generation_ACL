from contextlib import nullcontext

import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) and type(solution) is not np.ndarray:
            return False
        context = threadpool_limits(limits=1) if threadpool_limits is not None else nullcontext()
        with context:
            roots = np.roots(problem)
        reference = np.asarray(sorted(roots, key=lambda root: (root.real, root.imag), reverse=True), dtype=complex)
        candidate = np.asarray(solution, dtype=complex)
        if candidate.shape != reference.shape or not np.all(np.isfinite(candidate)):
            return False
        error = np.linalg.norm(candidate - reference) / (np.linalg.norm(reference) + 1e-12)
        return bool(error <= 1e-6)
    except Exception:
        return False

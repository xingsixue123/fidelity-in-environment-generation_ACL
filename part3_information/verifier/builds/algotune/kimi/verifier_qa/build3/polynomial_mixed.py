from contextlib import nullcontext
import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def _check(problem, solution):
    if not isinstance(solution, (list, tuple, np.ndarray)):
        return False
    coefficients = np.asarray(problem, dtype=float)
    if coefficients.ndim != 1:
        return False
    context = threadpool_limits(limits=1) if threadpool_limits is not None else nullcontext()
    with context:
        reference = np.roots(coefficients)
    reference = np.asarray(sorted(reference, key=lambda z: (z.real, z.imag), reverse=True), dtype=complex)
    answer = np.asarray(solution, dtype=complex)
    if answer.ndim != 1 or len(answer) != len(reference):
        return False
    if not np.all(np.isfinite(answer)) or not np.all(np.isfinite(reference)):
        return False
    error = np.linalg.norm(answer - reference) / (np.linalg.norm(reference) + 1e-12)
    return bool(error <= 1e-6)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False

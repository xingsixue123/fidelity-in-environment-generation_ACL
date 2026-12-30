import numpy as np
import scipy.linalg


def _reference_fails(A):
    try:
        X, _ = scipy.linalg.sqrtm(A, disp=False)
        X = np.asarray(X)
        return X.ndim != 2 or X.shape != A.shape or not np.all(np.isfinite(X))
    except BaseException:
        return True


def _check(problem, solution):
    if not isinstance(solution, dict) or not isinstance(solution.get('sqrtm'), dict) or 'X' not in solution['sqrtm']:
        return False
    A = np.asarray(problem['matrix'], dtype=complex)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
        return False
    raw_X = solution['sqrtm']['X']
    if not isinstance(raw_X, list):
        return False
    if len(raw_X) == 0:
        return _reference_fails(A)
    X = np.asarray(raw_X, dtype=complex)
    if X.shape != A.shape or not np.all(np.isfinite(X)):
        return False
    return bool(np.allclose(X @ X, A, rtol=1e-5, atol=1e-8))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False

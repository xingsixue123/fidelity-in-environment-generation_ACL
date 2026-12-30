"""Validator for the matrix_sqrt task (numpy + scipy).

solution = {'sqrtm': {'X': nested list}}.  Entries are converted with numpy's complex conversion (so strings such as
'1+2j' are fine).  The test is X @ X == A with rtol 1e-5, atol 1e-8 (elementwise, np.allclose semantics); like the
task owner specified, X X ~ A is the whole test (no reference is needed for a non-empty X).  An empty X is accepted
only if scipy's sqrtm (the reference) itself fails on A.
"""
import warnings

import numpy as np


def _to_complex(X):
    """Nested list/tuple (rows must be lists/tuples) -> complex128 2-D array, or None."""
    if not isinstance(X, (list, tuple)):
        return None
    for row in X:
        if not isinstance(row, (list, tuple)):
            return None
    raw = np.asarray(X)
    if raw.dtype.kind not in 'iufcU':
        return None
    a = raw.astype(np.complex128)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _reference_fails(A):
    import scipy.linalg
    try:
        scipy.linalg.sqrtm(A, disp=False)
    except Exception:
        return True
    return False


def _check(problem, solution):
    A = np.array(problem['matrix'], dtype=np.complex128)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0 or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict):
        return False
    sq = dict.get(solution, 'sqrtm')
    if not isinstance(sq, dict):
        return False
    Xraw = dict.get(sq, 'X')
    if isinstance(Xraw, (list, tuple)) and len(Xraw) == 0:
        return _reference_fails(A)
    X = _to_complex(Xraw)
    if X is None or X.shape != (n, n):
        return False
    R = X @ X
    return bool(np.all(np.abs(R - A) <= 1e-8 + 1e-5 * np.abs(A)))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

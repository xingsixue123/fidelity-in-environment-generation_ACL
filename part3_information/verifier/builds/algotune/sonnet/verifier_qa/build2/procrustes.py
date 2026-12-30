"""Validator for the procrustes task (numpy only).

solution = {'solution': G} with G an n x n real matrix.  Accepted if G matches the reference G = U V^T
(SVD of B A^T) with atol 1e-5 + rtol 1e-5, or - when the optimum is not unique (rank-deficient B A^T) - if G is
orthogonal (max |G^T G - I| <= 1e-6) and attains the optimal objective ||G A - B||_F^2 (rel. 1e-9).
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.array(problem['A'], dtype=np.float64)
    B = np.array(problem['B'], dtype=np.float64)
    if A.ndim != 2 or A.shape != B.shape or A.shape[0] == 0 or not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict):
        return False
    G = _real(dict.get(solution, 'solution'))
    if G is None or G.shape != (n, n):
        return False
    M = B @ A.T
    U, _, Vt = np.linalg.svd(M)
    Gref = U @ Vt
    if np.all(np.abs(G - Gref) <= 1e-5 + 1e-5 * np.abs(Gref)):
        return True
    # non-unique optimum: any orthogonal G with the optimal objective is fine
    if np.max(np.abs(G.T @ G - np.eye(n))) > 1e-6 or np.max(np.abs(G @ G.T - np.eye(n))) > 1e-6:
        return False
    f_ref = float(np.sum((Gref @ A - B) ** 2))
    f = float(np.sum((G @ A - B) ** 2))
    return f <= f_ref + 1e-9 * max(1.0, f_ref)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

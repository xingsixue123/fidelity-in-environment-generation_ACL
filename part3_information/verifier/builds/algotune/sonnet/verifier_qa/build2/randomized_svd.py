"""Validator for the randomized_svd task (numpy only).

solution = {'U': n x k, 'S': k, 'V': m x k} with k = n_components.  U and V need orthonormal columns (max abs deviation
of the Gram matrix from I <= 1e-5); S must be finite, non-negative and non-increasing (any increase rejects, ties fine);
and ||A - U diag(S) V^T||_F / max(1, ||A||_F) <= tol with
  tol = min(0.9, 0.5 * f_type * (1 + max(n, m) / 2000) * (1 + 2 (1 - k / min(n, m))))
  f_type = 2 (ill_conditioned), 1.5 (sparse), 0.8 (low_rank), 1 otherwise.
Singular values are not compared to a reference (this is the only accuracy test, as specified by the task owner).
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
    A = np.array(problem['matrix'], dtype=np.float64)
    if A.ndim != 2 or A.size == 0 or not np.all(np.isfinite(A)):
        return False
    n, m = A.shape
    k = int(problem['n_components'])
    if k < 1 or k > min(n, m):
        return False
    if not isinstance(solution, dict):
        return False
    U = _real(dict.get(solution, 'U'))
    S = _real(dict.get(solution, 'S'))
    V = _real(dict.get(solution, 'V'))
    if U is None or S is None or V is None:
        return False
    if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
        return False
    if np.any(S < 0) or np.any(np.diff(S) > 0):
        return False
    if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-5 or np.max(np.abs(V.T @ V - np.eye(k))) > 1e-5:
        return False
    mtype = problem.get('matrix_type') if isinstance(problem, dict) else None
    factor = {'ill_conditioned': 2.0, 'sparse': 1.5, 'low_rank': 0.8}.get(mtype, 1.0)
    tol = 0.5 * factor * (1.0 + max(n, m) / 2000.0) * (1.0 + 2.0 * (1.0 - k / min(n, m)))
    tol = min(tol, 0.9)
    err = np.linalg.norm(A - (U * S[None, :]) @ V.T) / max(1.0, np.linalg.norm(A))
    return bool(err <= tol)


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

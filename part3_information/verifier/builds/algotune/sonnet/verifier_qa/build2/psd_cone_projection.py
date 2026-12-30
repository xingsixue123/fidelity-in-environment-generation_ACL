"""Validator for the psd_cone_projection task (numpy only).

solution = {'X': matrix}.  X must be a finite real n x n matrix, symmetric (rtol 1e-5, atol 1e-8), positive
semidefinite (smallest eigenvalue >= -1e-5) and its objective ||A - X||_F^2 must be within a factor (1 + 1e-5) of
the optimum, which is the projection  sum_i max(lambda_i, 0) u_i u_i^T  (computed here with eigh).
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
    if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0 or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict):
        return False
    X = _real(dict.get(solution, 'X'))
    if X is None or X.shape != (n, n):
        return False
    if np.any(np.abs(X - X.T) > 1e-8 + 1e-5 * np.abs(X.T)):
        return False
    Xs = 0.5 * (X + X.T)
    if np.min(np.linalg.eigvalsh(Xs)) < -1e-5:
        return False
    As = 0.5 * (A + A.T)
    w, Q = np.linalg.eigh(As)
    Xref = (Q * np.maximum(w, 0.0)) @ Q.T
    f_ref = float(np.sum((A - Xref) ** 2))
    f = float(np.sum((A - X) ** 2))
    return f <= f_ref * (1.0 + 1e-5) + 1e-12 * max(1.0, float(np.sum(A * A)))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

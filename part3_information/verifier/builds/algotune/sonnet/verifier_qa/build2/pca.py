"""Validator for the pca task (numpy only; the reference is computed with an exact SVD of the centred data).

V must have shape (n_components, n_features), orthonormal rows (np.allclose(V V^T, I, rtol=1e-4, atol=1e-5)), and its
rows must be aligned, up to sign and IN ORDER, with the principal components of the centred data: for every component
i, 1 - |<v_i, r_i>| <= 1e-5 + 1e-4.  Components whose singular values are tied (relative gap <= 1e-8) are only
defined up to a rotation inside their eigenspace, so for those the test is that v_i lies in that eigenspace.
Rows beyond the numerical rank of the data (arbitrary null-space directions) are only required to be orthonormal.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _check(problem, solution):
    X = np.array(problem['X'], dtype=np.float64)
    k = int(problem['n_components'])
    if X.ndim != 2 or X.shape[0] == 0 or k < 1 or not np.all(np.isfinite(X)):
        return False
    m, d = X.shape
    if not _seq(solution):
        return False
    V = np.asarray(solution)
    if V.dtype.kind not in 'fiu':
        return False
    V = V.astype(np.float64)
    if V.shape != (k, d) or not np.all(np.isfinite(V)):
        return False
    if not np.allclose(V @ V.T, np.eye(k), rtol=1e-4, atol=1e-5):
        return False
    Xc = X - X.mean(axis=0)
    _, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    r = len(s)
    s0 = float(s[0]) if r else 0.0
    if s0 <= 0.0:
        return True  # constant data: every orthonormal V is a principal basis
    rank = int(np.sum(s > 1e-10 * s0))
    tol = 1e-5 + 1e-4
    # clusters of (numerically) tied singular values
    gap_tol = 1e-8 * s0
    cid = np.zeros(r, dtype=np.int64)
    for i in range(1, r):
        cid[i] = cid[i - 1] + (1 if (s[i - 1] - s[i]) > gap_tol else 0)
    for i in range(min(k, rank)):
        J = np.nonzero(cid == cid[i])[0]
        if len(J) == 1:
            c = abs(float(V[i] @ Vt[i]))
        else:
            c = float(np.linalg.norm(Vt[J] @ V[i]))
        if not (c >= 1.0 - tol):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

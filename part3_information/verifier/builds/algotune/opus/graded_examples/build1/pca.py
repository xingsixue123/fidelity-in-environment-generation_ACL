"""Validator for pca.

V must be a finite (n_components x n_features) array (list of lists or ndarray). With Xc the
column-centred data and lambda_1 >= lambda_2 >= ... the eigenvalues of Xc^T Xc, accept iff
  * rows are orthonormal: max |V V^T - I| <= 1e-6, and
  * row i captures the i-th principal variance: | ||Xc v_i||^2 - lambda_i | <= 1e-6 * lambda_i + 1e-10 * lambda_1
    for every i (so the rows are the principal axes, in decreasing-variance order, any sign).
The owner rejects the reference with its rows reversed, so the component order matters.
"""
import numpy as np

_ORTH_TOL = 1e-6
_VAR_RTOL = 1e-6
_VAR_ATOL = 1e-10


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        r = int(problem["n_components"])
        if X.ndim != 2 or r < 0:
            return False
        m, n = X.shape
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        try:
            V = np.asarray(solution)
        except Exception:
            return False
        if V.dtype.kind not in "iuf" or V.shape != (r, n):
            return False
        V = V.astype(float)
        if not np.all(np.isfinite(V)):
            return False
        if r == 0:
            return True
        if r > n:
            return False
        if np.max(np.abs(V @ V.T - np.eye(r))) > _ORTH_TOL:
            return False
        Xc = X - X.mean(axis=0)
        if n <= m:
            lam = np.linalg.eigvalsh(Xc.T @ Xc)[::-1]
        else:
            lam = np.linalg.eigvalsh(Xc @ Xc.T)[::-1]
            lam = np.concatenate([lam, np.zeros(max(0, n - lam.size))])
        lam = np.maximum(lam, 0.0)[:r]
        var = np.sum((Xc @ V.T) ** 2, axis=0)
        lam1 = float(lam[0]) if lam.size else 0.0
        return bool(np.all(np.abs(var - lam) <= _VAR_RTOL * lam + _VAR_ATOL * lam1 + 1e-300))
    except Exception:
        return False

"""Validator for pca: V (n_components x n_features) with orthonormal rows maximising ||(X - mean) V^T||_F^2.
Any orthonormal basis of the top-k principal subspace is accepted (rotations / sign flips inside the subspace do
not change the objective). The objective must be within 1e-10 (relative) of the optimum sum_{i<=k} sigma_i^2."""
import numpy as np


def is_solution(problem, solution):
    try:
        X = np.asarray(problem['X'], dtype=np.float64)
        k = int(problem['n_components'])
        if X.ndim != 2:
            return False
        m, d = X.shape
        V = np.asarray(solution)
        if V.dtype.kind not in 'fiu':
            return False
        V = V.astype(np.float64)
        if V.shape != (k, d) or not np.all(np.isfinite(V)):
            return False
        if k > min(m, d) and k > d:
            return False
        # orthonormal rows
        if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-8:
            return False
        Xc = X - X.mean(axis=0, keepdims=True)
        s = np.linalg.svd(Xc, compute_uv=False)
        opt = float(np.sum(s[:k] ** 2))
        val = float(np.sum((Xc @ V.T) ** 2))
        return bool(val >= opt * (1.0 - 1e-10) - 1e-12)
    except Exception:
        return False

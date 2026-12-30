"""Validator for pca: V (n_components x n_features) must have orthonormal rows and (numerically) maximise
||(X - mean) V^T||_F^2.  Any orthonormal basis of an optimal subspace is accepted (any row order / signs / rotations).

Optimality is measured as the loss of captured energy, compared with the energy left over by the optimal rank-k
subspace: loss <= 1e-5 * (optimal residual energy) + 1e-12 * (total energy).
"""
import numpy as np


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        X = _real_array(problem['X'])
        k = int(problem['n_components'])
        if X is None or X.ndim != 2 or k < 1:
            return False
        m, d = X.shape
        if k > min(m, d):
            return False
        V = _real_array(solution)
        if V is None or V.shape != (k, d):
            return False
        # orthonormal rows
        if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-8:
            return False
        Xc = X - X.mean(axis=0)
        s = np.linalg.svd(Xc, compute_uv=False)
        total = float(np.sum(s ** 2))
        opt = float(np.sum(s[:k] ** 2))
        resid_opt = max(total - opt, 0.0)
        captured = float(np.sum((Xc @ V.T) ** 2))
        loss = opt - captured
        return bool(loss <= 1e-5 * resid_opt + 1e-12 * total)
    except Exception:
        return False

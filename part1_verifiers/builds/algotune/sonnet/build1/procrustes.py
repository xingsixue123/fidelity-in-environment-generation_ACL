"""Validator for procrustes: G orthogonal and minimising ||G A - B||_F."""
import numpy as np


def _real_matrix(x):
    a = np.asarray(x)
    if a.dtype.kind == 'c':
        if np.any(a.imag != 0):
            raise ValueError('complex')
        a = a.real
    if a.dtype.kind not in 'fiu':
        raise ValueError('non numeric')
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError('non finite')
    return a


def is_solution(problem, solution):
    try:
        A = np.asarray(problem['A'], dtype=np.float64)
        B = np.asarray(problem['B'], dtype=np.float64)
        if A.ndim != 2 or A.shape != B.shape:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'solution' not in solution:
            return False
        G = _real_matrix(solution['solution'])
        if G.shape != (n, n):
            return False
        # orthogonality (both G^T G = I and G G^T = I)
        if np.max(np.abs(G.T @ G - np.eye(n)), initial=0.0) > 1e-8:
            return False
        if np.max(np.abs(G @ G.T - np.eye(n)), initial=0.0) > 1e-8:
            return False
        # optimal value: min ||GA-B||^2 = ||A||^2 + ||B||^2 - 2 * nuclear_norm(B A^T)
        M = B @ A.T
        nuc = np.sum(np.linalg.svd(M, compute_uv=False))
        sA = float(np.sum(A * A))
        sB = float(np.sum(B * B))
        opt = sA + sB - 2.0 * nuc
        val = float(np.sum((G @ A - B) ** 2))
        tol = 1e-8 * (sA + sB) + 1e-12
        return bool(val <= opt + tol)
    except Exception:
        return False

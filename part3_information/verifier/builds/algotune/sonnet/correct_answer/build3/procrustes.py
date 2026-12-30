"""Validator for procrustes: G orthogonal and minimising ||G A - B||_F (optimal value from the SVD solution)."""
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
        A = _real_array(problem['A'])
        B = _real_array(problem['B'])
        if A is None or B is None or A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'solution' not in solution:
            return False
        G = _real_array(solution['solution'])
        if G is None or G.shape != (n, n):
            return False
        if n == 0:
            return True
        # orthogonality: G^T G = G G^T = I
        I = np.eye(n)
        if np.max(np.abs(G.T @ G - I)) > 1e-8 or np.max(np.abs(G @ G.T - I)) > 1e-8:
            return False
        # optimality: compare with the closed-form optimum  G* = U V^T,  B A^T = U S V^T
        M = B @ A.T
        U, S, Vt = np.linalg.svd(M)
        Gs = U @ Vt
        f_opt = np.linalg.norm(Gs @ A - B) ** 2
        f = np.linalg.norm(G @ A - B) ** 2
        scale = np.linalg.norm(A) ** 2 + np.linalg.norm(B) ** 2
        if f > f_opt + 1e-11 * max(scale, 1e-300) + 1e-12 * max(f_opt, 1.0):
            return False
        return True
    except Exception:
        return False

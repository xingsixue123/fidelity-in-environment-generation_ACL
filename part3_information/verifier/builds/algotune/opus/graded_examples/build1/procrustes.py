"""Validator for procrustes.

solution = {"solution": G} with G a finite n x n matrix. Accept iff G is orthogonal
(max |G^T G - I| <= 1e-6) and G equals the optimal G* = U V^T (SVD of M = B A^T, unique when M is
nonsingular) entry-wise within 1e-6. If M is numerically singular (optimum not unique) the
closeness test is replaced by the objective test ||GA - B||_F^2 <= f* + 1e-9 * max(1, f*).
"""
import numpy as np

_ORTH_TOL = 1e-6
_G_TOL = 1e-6


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape != B.shape:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        Gs = solution["solution"]
        if Gs is None or isinstance(Gs, (str, bytes, dict)):
            return False
        try:
            G = np.asarray(Gs)
        except Exception:
            return False
        if G.dtype.kind not in "iuf" or G.shape != (n, n):
            return False
        G = G.astype(float)
        if not np.all(np.isfinite(G)):
            return False
        if n == 0:
            return True
        if np.max(np.abs(G.T @ G - np.eye(n))) > _ORTH_TOL:
            return False
        M = B @ A.T
        U, s, Vt = np.linalg.svd(M)
        Gopt = U @ Vt
        if s[-1] > 1e-10 * max(s[0], 1e-300):
            return bool(np.max(np.abs(G - Gopt)) <= _G_TOL)
        f = float(np.linalg.norm(G @ A - B) ** 2)
        fopt = float(np.linalg.norm(Gopt @ A - B) ** 2)
        return bool(f <= fopt + 1e-9 * max(1.0, fopt))
    except Exception:
        return False

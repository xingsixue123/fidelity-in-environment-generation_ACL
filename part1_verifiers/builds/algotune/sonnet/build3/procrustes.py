"""Validator for procrustes (orthogonal Procrustes: min_G ||G A - B||_F over orthogonal G).

solution = {'solution': n x n real matrix G}. Accepted iff
  * G is real, finite, n x n and orthogonal: max |G^T G - I| <= 1e-8 and max |G G^T - I| <= 1e-8;
  * ||G A - B||_F^2 <= f* + 1e-11 * (||A||_F^2 + ||B||_F^2), where f* = ||A||^2 + ||B||^2 - 2 * sum(svd(B A^T))
    is the exact optimum (any optimal G is accepted if the optimum is not unique).
"""
import numpy as np


def _real_matrix(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    if a.dtype == object or a.dtype.kind not in "fiu":
        raise ValueError
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def is_solution(problem, solution):
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        G = _real_matrix(solution["solution"], (n, n))
        I = np.eye(n)
        if np.max(np.abs(G.T @ G - I)) > 1e-8 or np.max(np.abs(G @ G.T - I)) > 1e-8:
            return False
        s = np.linalg.svd(B @ A.T, compute_uv=False)
        total = float(np.sum(A * A) + np.sum(B * B))
        fstar = total - 2.0 * float(s.sum())
        R = G @ A - B
        f = float(np.sum(R * R))
        return bool(f <= fstar + 1e-11 * total)
    except Exception:
        return False

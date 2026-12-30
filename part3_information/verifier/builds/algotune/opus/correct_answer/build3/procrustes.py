"""Validator for the procrustes task.

G must be orthogonal (G^T G = I) and minimise ||G A - B||_F.  For orthogonal G,
||GA - B||_F^2 = ||A||^2 + ||B||^2 - 2 tr(G^T M) with M = B A^T, whose maximum over
orthogonal G is the nuclear norm of M.  We check orthogonality tightly and that
tr(G^T M) reaches the nuclear norm up to a small relative tolerance.
"""
import numpy as np


def _real_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    B = np.asarray(problem["B"], dtype=np.float64)
    if A.ndim != 2 or A.shape != B.shape:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = _real_matrix(solution["solution"], (n, n))
    if G is None:
        return False
    if n == 0:
        return True
    I = np.eye(n)
    if np.max(np.abs(G.T @ G - I)) > 1e-9 or np.max(np.abs(G @ G.T - I)) > 1e-9:
        return False
    M = B @ A.T
    s = np.linalg.svd(M, compute_uv=False)
    nuc = float(np.sum(s))
    val = float(np.sum(G * M))  # tr(G^T M)
    # Optimality gap in the objective ||GA-B||^2 is 2*(nuc - val).
    scale = max(nuc, 1e-300)
    if not np.isfinite(val) or nuc - val > 1e-10 * scale:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

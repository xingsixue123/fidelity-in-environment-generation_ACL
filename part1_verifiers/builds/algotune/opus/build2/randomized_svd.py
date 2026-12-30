"""Validator for the randomized_svd task.

Solution: {"U": (n, k), "S": (k,), "V": (m, k)} with k = n_components, A ~= U diag(S) V^T.
Accepted iff
  * U and V have orthonormal columns (||U^T U - I||_F, ||V^T V - I||_F <= 1e-6 * sqrt(k)),
  * S is finite and non-negative (any order),
  * S is consistent with U, V: |S_i - u_i^T A v_i| <= 1e-5 * max(S_ref) (true for every Rayleigh-Ritz /
    exact SVD), and
  * the rank-k approximation is as good as the reference's: ||A - U diag(S) V^T||_F <=
    1.01 * ||A - U_ref diag(S_ref) V_ref^T||_F + 1e-9 ||A||_F, where the reference is the task's own
    deterministic call sklearn.utils.extmath.randomized_svd(..., random_state=42).  The 1% slack absorbs the
    run-to-run variation of randomized methods on matrices without a spectral gap (measured <= 0.4%);
    an exact truncated SVD always passes.
"""
import numbers

import numpy as np

ORTHO_TOL = 1e-6
S_RTOL = 1e-5
ERR_FACTOR = 1.01
ERR_ABS_RTOL = 1e-9


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    k = problem["n_components"]
    if isinstance(k, bool) or int(k) != k or A.ndim != 2:
        return False
    k = int(k)
    n, m = A.shape
    if k < 1 or k > min(n, m):
        return False
    if not isinstance(solution, dict):
        return False
    for key in ("U", "S", "V"):
        if key not in solution:
            return False
    U = _real_array(solution["U"])
    S = _real_array(solution["S"])
    V = _real_array(solution["V"])
    if U is None or S is None or V is None:
        return False
    if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
        return False
    if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
        return False

    # orthonormal columns
    for M in (U, V):
        G = M.T @ M
        G[np.diag_indices(k)] -= 1.0
        if not (np.linalg.norm(G) <= ORTHO_TOL * np.sqrt(k)):
            return False

    # reference (deterministic: fixed random_state, exactly as in the task)
    from sklearn.utils.extmath import randomized_svd
    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    smax = float(np.max(sr)) if sr.size else 0.0

    if np.any(S < -S_RTOL * smax):
        return False

    AV = A @ V
    proj = np.einsum("ij,ij->j", U, AV)               # u_i^T A v_i
    if np.any(np.abs(S - proj) > S_RTOL * max(smax, 1e-300)):
        return False

    normA = float(np.linalg.norm(A))
    err = float(np.linalg.norm(A - (U * S) @ V.T))
    err_ref = float(np.linalg.norm(A - (Ur * sr) @ Vtr))
    if not (err <= ERR_FACTOR * err_ref + ERR_ABS_RTOL * normA):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

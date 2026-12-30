"""Validator for randomized_svd.

solution = {"U": n x k, "S": k, "V": m x k} (arrays or nested lists, finite), k = n_components.
Accept iff
  * U and V have orthonormal columns: max |U^T U - I|, max |V^T V - I| <= 1e-5 (float32-friendly),
  * S is non-negative and sorted in descending order (tolerance 1e-7 * S[0]),
  * the approximation is good: with e = ||A - U diag(S) V^T||_F / ||A||_F and e* the optimal rank-k
    error (Eckart-Young), e <= e* + 0.3 * (1 - e*), i.e. the answer captures at least 70% of the
    improvement the best rank-k approximation achieves over the zero matrix.
The task asks for an *approximate* (randomized) SVD and the owner accepts float32, zero-power-
iteration sketches whose error is ~10x optimal (e ~ 0.1 vs e* ~ 0.008), hence the generous bound.
"""
import numpy as np

_ORTH_TOL = 1e-5
_CAPTURE = 0.7


def _arr(obj, shape):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    try:
        a = np.asarray(obj)
    except Exception:
        return None
    if a.dtype.kind not in "iuf" or a.shape != shape:
        return None
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _top_singular_values(A, k):
    n, m = A.shape
    if min(n, m) <= 2000:
        return np.linalg.svd(A, compute_uv=False)[:k]
    from sklearn.utils.extmath import randomized_svd

    _, s, _ = randomized_svd(A, n_components=k, n_oversamples=max(10, k // 2), n_iter=8,
                             random_state=0)
    return s


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if A.ndim != 2 or k < 1:
            return False
        n, m = A.shape
        if k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
            return False
        U = _arr(solution["U"], (n, k))
        S = _arr(solution["S"], (k,))
        V = _arr(solution["V"], (m, k))
        if U is None or S is None or V is None:
            return False
        if np.max(np.abs(U.T @ U - np.eye(k))) > _ORTH_TOL:
            return False
        if np.max(np.abs(V.T @ V - np.eye(k))) > _ORTH_TOL:
            return False
        if np.any(S < 0):
            return False
        if k > 1 and np.any(np.diff(S) > 1e-7 * max(float(S[0]), 1e-300)):
            return False
        nA = float(np.linalg.norm(A))
        if nA == 0.0:
            return bool(np.all(S == 0))
        err = float(np.linalg.norm(A - (U * S) @ V.T)) / nA
        s = _top_singular_values(A, k)
        opt = float(np.sqrt(max(0.0, nA * nA - float(np.sum(s ** 2))))) / nA
        return bool(err <= opt + (1.0 - _CAPTURE) * (1.0 - opt))
    except Exception:
        return False

"""Validator for randomized_svd.

solution = {"U": n x k, "S": k, "V": m x k}, k = n_components (clipped to min(n, m)).  Required: finite; U and V have
orthonormal columns (max deviation 1e-6); S non-negative and non-increasing; and the approximation A ~ U diag(S) V^T is
accurate: err = ||A - U S V^T||_F satisfies  err^2 - opt^2 <= max(1e-6 ||A||_F^2, 100 (ref^2 - opt^2)) where opt is the error of the
best rank-k approximation (exact truncated SVD) and ref the error of the reference randomized SVD (sklearn, 5 or 10 power
iterations).  I.e. exact truncated SVDs and randomized SVDs of reference quality or better are accepted; one-pass / sloppy
approximations with a visibly larger error are not.
"""
import numpy as np

_ORTH = 1e-6


def _mat(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USVc":
        raise ValueError
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _check(problem, solution):
    from sklearn.utils.extmath import randomized_svd

    A = np.asarray(problem["matrix"], dtype=float)
    if A.ndim != 2 or not np.all(np.isfinite(A)):
        return False
    n, m = A.shape
    k = min(int(problem["n_components"]), n, m)
    if k < 1 or not isinstance(solution, dict) or any(key not in solution for key in ("U", "S", "V")):
        return False
    U = _mat(solution["U"])
    S = _mat(solution["S"])
    V = _mat(solution["V"])
    if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
        return False
    if np.max(np.abs(U.T @ U - np.eye(k))) > _ORTH or np.max(np.abs(V.T @ V - np.eye(k))) > _ORTH:
        return False
    if np.any(S < 0) or (k > 1 and np.any(np.diff(S) > 1e-9 * max(1.0, float(S.max())))):
        return False

    fro2 = float(np.sum(A * A))
    sv = np.linalg.svd(A, compute_uv=False)
    opt2 = float(np.sum(sv[k:] ** 2))
    R = A - (U * S) @ V.T
    err2 = float(np.sum(R * R))

    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    ref2 = float(np.sum((A - (Ur * Sr) @ Vtr) ** 2))
    allowed = max(1e-6 * fro2, 100.0 * max(ref2 - opt2, 0.0))
    return err2 - opt2 <= allowed


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):
            return bool(_check(problem, solution))
    except Exception:
        return False

"""Validator for the randomized_svd task.

With k = n_components the answer must contain U (n x k), S (k,), V (m x k), all finite, with
  * orthonormal columns: max |U^T U - I|, max |V^T V - I| <= 1e-6;
  * S >= 0 (order not enforced);
  * approximation quality at least that of the reference: ||A - U diag(S) V^T||_F <= (1 + 1e-6) * e_ref
    (+ 1e-12 ||A||_F), where e_ref is the error of the task's reference (sklearn randomized_svd with the task's
    n_iter and random_state=42).  For the generated low-rank-plus-noise matrices e_ref equals the optimal rank-k
    error to ~1e-15, so this requires an (essentially) exact truncated SVD; e.g. one power iteration (excess error
    ~1e-7) passes, zero power iterations (excess 1e-2 .. 1e0) does not.
"""
import numpy as np

ORTH_TOL = 1e-6
ERR_RTOL = 1e-6


def _matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
        if arr.dtype == object or arr.dtype.kind not in "iuf":
            arr = np.asarray(x, dtype=np.float64)
        arr = np.asarray(arr, dtype=np.float64)
    except Exception:
        return None
    if arr.shape != shape or not np.all(np.isfinite(arr)):
        return None
    return arr


def _recon_error(A, U, S, V):
    n = A.shape[0]
    US = U * S
    total = 0.0
    step = max(1, 4_000_000 // max(1, A.shape[1]))
    for s in range(0, n, step):
        R = A[s:s + step] - US[s:s + step] @ V.T
        total += float(np.einsum("ij,ij->", R, R))
    return float(np.sqrt(total))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2:
        return False
    n, m = A.shape
    k = int(problem["n_components"])
    if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
        return False
    U = _matrix(solution["U"], (n, k))
    V = _matrix(solution["V"], (m, k))
    S_raw = solution["S"]
    if S_raw is None or isinstance(S_raw, (str, bytes, dict, set)):
        return False
    S = _matrix(np.asarray(S_raw, dtype=np.float64).ravel() if np.ndim(S_raw) <= 1 else None, (k,))
    if U is None or V is None or S is None:
        return False
    if k == 0:
        return True
    if np.max(np.abs(U.T @ U - np.eye(k))) > ORTH_TOL:
        return False
    if np.max(np.abs(V.T @ V - np.eye(k))) > ORTH_TOL:
        return False
    a_norm = float(np.linalg.norm(A))
    if np.any(S < -1e-12 * max(a_norm, 1e-300)):
        return False
    err = _recon_error(A, U, S, V)

    from sklearn.utils.extmath import randomized_svd
    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    e_ref = _recon_error(A, Ur, sr, Vtr.T)
    return err <= (1.0 + ERR_RTOL) * e_ref + 1e-12 * a_norm

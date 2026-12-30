"""Validator for randomized_svd (approximate truncated SVD, k = n_components).

Accepted iff U (n x k), S (k,), V (m x k) are finite, U and V have orthonormal columns (|U^T U - I|, |V^T V - I|
<= 1e-4 entrywise, float32 accuracy allowed), S is non-negative and sorted in descending order, and the relative
reconstruction error ||A - U diag(S) V^T||_F / ||A||_F is <= max(0.2, 1.1 * e_ref), where e_ref is the relative
error of the reference solve() (sklearn randomized_svd, n_iter 5 / 10, random_state 42). The task asks for an
approximation; the owner's graded example (a 0-power-iteration float32 sketch, relative error 0.07-0.107 on the
graded instances and up to ~0.15 at other sizes) is accepted, so the absolute level is set to 0.2.
"""
import numpy as np

_ORTH_TOL = 1e-4
_ABS_REL_ERR = 0.2
_REF_FACTOR = 1.1


def _mat(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf" or a.shape != shape:
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2:
        return False
    n, m = A.shape
    k = int(problem["n_components"])
    if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
        return False
    U = _mat(solution["U"], (n, k))
    S = _mat(solution["S"], (k,))
    V = _mat(solution["V"], (m, k))
    if U is None or S is None or V is None:
        return False
    if k == 0:
        return True
    if np.max(np.abs(U.T @ U - np.eye(k))) > _ORTH_TOL or np.max(np.abs(V.T @ V - np.eye(k))) > _ORTH_TOL:
        return False
    smax = max(float(np.max(np.abs(S))), 1e-300)
    if np.any(S < -1e-6 * smax) or np.any(np.diff(S) > 1e-6 * smax):
        return False
    normA = max(float(np.linalg.norm(A)), 1e-300)
    err = np.linalg.norm(A - (U * S) @ V.T) / normA

    from sklearn.utils.extmath import randomized_svd
    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    ref_err = np.linalg.norm(A - (Ur * sr) @ Vtr) / normA
    return bool(err <= max(_ABS_REL_ERR, _REF_FACTOR * ref_err))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

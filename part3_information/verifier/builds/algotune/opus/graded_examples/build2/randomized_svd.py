"""Validator for randomized_svd (approximate truncated SVD).

Solution {"U": (n, k), "S": (k,), "V": (m, k)} with k = n_components (lists or arrays).  Checks: finite; U and V
have orthonormal columns (max |U^T U - I|, |V^T V - I| <= 1e-5, so float32 results are fine); S >= 0; and the
rank-k reconstruction is good:  rel = ||A - U diag(S) V^T||_F / max(1, ||A||_F) must be <= tol with
    tol = 0.5 * type_factor * (1 + max(n, m) / 2000) * (1 + 0.5 * k / min(n, m)),
    type_factor = 0.8 (low_rank), 2 (ill_conditioned), 1.5 (sparse), 1 otherwise,
or no worse (+0.1%) than the reference sklearn randomized_svd (same settings as the task module), or within 1e-6
(relative) of the optimal rank-k error (Eckart-Young) - so the reference and an exact truncated SVD always pass.
The task asks for an approximation and the owner accepts a crude float32 randomized SVD without power iterations or
oversampling (about 10x the optimal error), hence the deliberately loose bound.
"""
import numpy as np

_ORTH_TOL = 1e-5


def _arr(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf":
        return None
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=float)
    if A.ndim != 2:
        return False
    n, m = A.shape
    k = int(problem["n_components"])
    if k < 1 or k > min(n, m):
        return False
    if not isinstance(solution, dict) or any(key not in solution for key in ("U", "S", "V")):
        return False
    U = _arr(solution["U"], (n, k))
    S = _arr(solution["S"], (k,))
    V = _arr(solution["V"], (m, k))
    if U is None or S is None or V is None:
        return False
    if np.any(S < 0):
        return False
    I = np.eye(k)
    if np.max(np.abs(U.T @ U - I)) > _ORTH_TOL or np.max(np.abs(V.T @ V - I)) > _ORTH_TOL:
        return False
    normA = float(np.linalg.norm(A))
    rel = float(np.linalg.norm(A - (U * S) @ V.T)) / max(1.0, normA)
    mtype = problem.get("matrix_type", "") if isinstance(problem, dict) else ""
    tol = 0.5
    if mtype == "ill_conditioned":
        tol *= 2.0
    elif mtype == "sparse":
        tol *= 1.5
    elif mtype == "low_rank":
        tol *= 0.8
    tol *= 1.0 + max(n, m) / 1000.0 * 0.5
    tol *= 1.0 + 0.5 * (k / min(n, m))
    if rel <= tol:
        return True
    try:
        from sklearn.utils.extmath import randomized_svd
        n_iter = 10 if mtype == "ill_conditioned" else 5
        Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        ref_rel = float(np.linalg.norm(A - (Ur * sr) @ Vtr)) / max(1.0, normA)
        if rel <= ref_rel * (1 + 1e-3) + 1e-12:
            return True
    except Exception:
        pass
    sv = np.linalg.svd(A, compute_uv=False)
    opt = float(np.sqrt(np.sum(sv[k:] ** 2))) / max(1.0, normA)
    return rel <= opt * (1 + 1e-6) + 1e-12


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

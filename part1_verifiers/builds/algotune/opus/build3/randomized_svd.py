"""Validator for the randomized_svd task.

Accepted: {"U": (n, k), "S": (k,), "V": (m, k)} finite real arrays (k = n_components) such that
  * U and V have orthonormal columns (max |U^T U - I|, |V^T V - I| <= 1e-8),
  * S >= 0 and, sorted descending, matches the top-k singular values of A: max |S - sigma| <= 1e-8 sigma_1,
  * the rank-k reconstruction is near-optimal (Eckart-Young):
        ||A - U diag(S) V^T||_F <= (1 + 1e-6) ||A - A_k||_F + 1e-9 ||A||_F.
The order of the components is not checked (U, S, V must be consistent with each other). The thresholds accept
any randomized SVD with >= 1 power iteration on the generated (low-rank + noise) matrices as well as exact SVDs.
For matrices where the reference itself (sklearn randomized_svd, random_state=42) does not reach these
thresholds (possible for non-default matrix_type values), the candidate is instead required to be at least as
accurate as the reference up to a factor (singular values: 10x the reference error; reconstruction:
(1 + 1e-3) x the reference error).
"""
import numpy as np

ORTH_TOL = 1e-8
SV_TOL = 1e-8
REC_TOL = 1e-6


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _metrics(A, U, S, V, sigma, k):
    rec = float(np.linalg.norm(A - (U * S) @ V.T))
    sv_err = float(np.max(np.abs(np.sort(S)[::-1] - sigma[:k]))) if k else 0.0
    return rec, sv_err


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    k = int(problem["n_components"])
    if A.ndim != 2:
        return False
    n, m = A.shape
    if k < 1 or k > min(n, m):
        return False
    if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
        return False
    U = _real_array(solution["U"])
    S = _real_array(solution["S"])
    V = _real_array(solution["V"])
    if U is None or S is None or V is None:
        return False
    if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
        return False
    for Q in (U, V):
        G = Q.T @ Q
        G[np.diag_indices(k)] -= 1.0
        if np.max(np.abs(G)) > ORTH_TOL:
            return False
    sigma = np.linalg.svd(A, compute_uv=False)
    s1 = float(sigma[0]) if sigma.size else 0.0
    if np.any(S < -1e-12 * max(s1, 1e-300)):
        return False
    normA = float(np.linalg.norm(A))
    opt = float(np.sqrt(np.sum(sigma[k:] ** 2)))
    rec, sv_err = _metrics(A, U, S, V, sigma, k)
    rec_limit = (1.0 + REC_TOL) * opt + 1e-9 * normA
    sv_limit = SV_TOL * s1 + 1e-300
    if rec <= rec_limit and sv_err <= sv_limit:
        return True
    # fallback: hold the candidate to the accuracy the reference achieves on this matrix
    from sklearn.utils.extmath import randomized_svd
    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    rec_r, sv_err_r = _metrics(A, Ur, Sr, Vtr.T, sigma, k)
    if rec_r <= rec_limit and sv_err_r <= sv_limit:
        return False  # the reference meets the strict thresholds, so the candidate must too
    return rec <= max(rec_limit, (1.0 + 1e-3) * rec_r) and sv_err <= max(sv_limit, 10.0 * sv_err_r)

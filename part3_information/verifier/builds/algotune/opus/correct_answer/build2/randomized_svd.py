"""Validator for the randomized_svd task (rank-k truncated SVD, k = n_components).

Required: U (n x k) and V (m x k) with orthonormal columns (max |U^T U - I|, |V^T V - I| <= 1e-8), S (k,) finite
and >= 0, and the triplets must form an accurate top-k SVD:
  * sorted S matches the true k largest singular values within 1e-6 relative (+1e-12 * sigma_1), and
  * ||A - U diag(S) V^T||_F <= (1 + 1e-6) * optimal rank-k error (+1e-10 * ||A||_F).
The true top-k singular values come from a randomized SVD with more oversampling than
the reference (exact to machine precision on the generated low-rank + noise matrices). If those fixed tolerances
fail, the answer is still accepted when it is at least as accurate as the reference algorithm itself on this
instance (singular-value errors <= 10x the reference's, reconstruction error <= the reference's * (1 + 1e-6)),
which only matters for matrix types where the reference is itself approximate. S need not be sorted, but the
columns of U and V must correspond to the entries of S. "V" must be m x k (not V^T).
"""
import numbers
import warnings

import numpy as np
from sklearn.utils.extmath import randomized_svd

_ORTHO_TOL = 1e-8
_SV_RTOL = 1e-6
_REC_RTOL = 1e-6


def _as_real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2:
        return False
    n, m = A.shape
    k = int(problem["n_components"])
    if k < 1 or k > min(n, m):
        return False
    if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
        return False
    U = _as_real_array(solution["U"])
    S = _as_real_array(solution["S"])
    V = _as_real_array(solution["V"])
    if U is None or S is None or V is None:
        return False
    if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
        return False
    if np.any(S < 0):
        return False
    I = np.eye(k)
    if np.max(np.abs(U.T @ U - I)) > _ORTHO_TOL or np.max(np.abs(V.T @ V - I)) > _ORTHO_TOL:
        return False

    normA = float(np.linalg.norm(A))
    rec = float(np.linalg.norm(A - (U * S) @ V.T))
    s_sub = np.sort(S)[::-1]

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, s_true, _ = randomized_svd(A, k, n_oversamples=max(20, k // 10), n_iter=5, random_state=0)
    s_true = np.sort(s_true)[::-1]
    opt = float(np.sqrt(max(normA ** 2 - float(np.sum(s_true ** 2)), 0.0)))
    sv_err = np.abs(s_sub - s_true)
    sv_tol = _SV_RTOL * s_true + 1e-12 * s_true[0]
    if np.all(sv_err <= sv_tol) and rec <= opt * (1 + _REC_RTOL) + 1e-10 * normA:
        return True

    # fallback: at least as accurate as the reference algorithm on this instance
    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        Ur, sr, Vtr = randomized_svd(A, k, n_iter=n_iter, random_state=42)
    rec_ref = float(np.linalg.norm(A - (Ur * sr) @ Vtr))
    ref_err = np.abs(np.sort(sr)[::-1] - s_true)
    if not np.all(sv_err <= 10.0 * ref_err + sv_tol):
        return False
    return bool(rec <= max(rec_ref, opt) * (1 + _REC_RTOL) + 1e-10 * normA)

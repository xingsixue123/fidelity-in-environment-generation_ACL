"""Validator for the randomized_svd task.

Checks (all on the full output):
  * solution is a dict with keys U (n,k), S (k,), V (m,k): real numeric, finite, exact shapes
  * U and V have orthonormal columns (max |Gram - I| <= 1e-3)
  * S is non-negative and sorted in non-increasing order
  * S is consistent with the vectors:  S_i ~= u_i^T A v_i
  * the rank-k reconstruction U diag(S) V^T is a good approximation of A: its squared Frobenius error
    exceeds the reference randomized-SVD error by at most 5% of the energy the reference captures.
"""
import numpy as np

_ORTH_TOL = 1e-3
_DEFICIENCY_TOL = 0.05
_S_REL_TOL = 5e-3
_S_ABS_TOL = 2e-5


def _as_real_array(x):
    if isinstance(x, np.ndarray):
        a = x
    elif isinstance(x, (list, tuple)):
        a = np.asarray(x)
    else:
        return None
    if a.dtype.kind not in 'fiu':  # reject bool / complex / object / str
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _ref_solve(A, k, matrix_type):
    from sklearn.utils.extmath import randomized_svd
    n_iter = 10 if matrix_type == 'ill_conditioned' else 5
    U, s, Vt = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    return U, s, Vt.T


def _err2(A, a2, U, S, V):
    """Exact ||A - U diag(S) V^T||_F^2 without forming the n x m reconstruction; also returns u_i^T A v_i."""
    AV = A @ V
    M = U.T @ AV
    c = np.diag(M).copy()
    UU = U.T @ U
    VV = V.T @ V
    err2 = a2 - 2.0 * float(np.dot(S, c)) + float(np.einsum('i,ij,ij,j->', S, UU, VV, S))
    return max(err2, 0.0), c


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem['matrix'], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        k = int(problem['n_components'])
        if k < 1 or k > min(n, m):
            return False
        for key in ('U', 'S', 'V'):
            if key not in solution:
                return False
        U = _as_real_array(solution['U'])
        S = _as_real_array(solution['S'])
        V = _as_real_array(solution['V'])
        if U is None or S is None or V is None:
            return False
        if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
            return False
        # orthonormal columns
        if np.max(np.abs(U.T @ U - np.eye(k))) > _ORTH_TOL:
            return False
        if np.max(np.abs(V.T @ V - np.eye(k))) > _ORTH_TOL:
            return False
        # singular values: non-negative, non-increasing
        if np.any(S < 0):
            return False
        smax = float(S.max())
        if k > 1 and np.any(S[1:] > S[:-1] * (1 + 1e-6) + 1e-9 * smax):
            return False
        a2 = float(np.sum(A * A))
        err2, c = _err2(A, a2, U, S, V)
        # S consistent with the singular vectors (Rayleigh quotients)
        if np.any(np.abs(S - c) > _S_REL_TOL * np.abs(S) + _S_ABS_TOL * max(smax, 1e-300)):
            return False
        # approximation quality relative to the reference randomized SVD
        Ur, Sr, Vr = _ref_solve(A, k, problem.get('matrix_type', 'low_rank'))
        ref_err2, _ = _err2(A, a2, Ur, Sr, Vr)
        captured_ref = max(a2 - ref_err2, 0.0)
        if err2 > ref_err2 + _DEFICIENCY_TOL * captured_ref + 1e-10 * a2:
            return False
        return True
    except Exception:
        return False

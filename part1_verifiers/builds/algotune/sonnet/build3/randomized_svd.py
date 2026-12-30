"""Validator for randomized_svd (approximate rank-k SVD, k = n_components).

solution = {'U': n x k, 'S': k, 'V': m x k}  (V holds the right singular vectors as columns, A ~ U diag(S) V^T).
Accepted iff
  * shapes are exactly (n, k), (k,), (m, k), all finite and real;
  * U and V have orthonormal columns (max |U^T U - I| <= 1e-8, same for V), S is non-negative and non-increasing;
  * the Frobenius reconstruction error e = ||A - U diag(S) V^T||_F is within 0.1% of the better of
      - e_opt = sqrt(sum_{i>k} sigma_i^2), the Eckart-Young optimum (exact truncated SVD), and
      - e_ref, the error of the reference (sklearn randomized_svd, n_iter 5 / 10 for 'ill_conditioned', seed 42).
    For the default low-rank instances e_ref == e_opt to ~1e-9, so effectively "(near-)exact truncated SVD quality";
    for harder matrix types the reference itself is slightly above optimal and sets the bar.
"""
import numpy as np


def _mat(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    if a.dtype == object or a.dtype.kind not in "fiu":
        raise ValueError
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def is_solution(problem, solution):
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = problem["n_components"]
        if A.ndim != 2 or not np.all(np.isfinite(A)) or isinstance(k, (bool, np.bool_)) or int(k) != k:
            return False
        k = int(k)
        n, m = A.shape
        if k < 1 or k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
            return False
        U = _mat(solution["U"], (n, k))
        S = _mat(solution["S"], (k,))
        V = _mat(solution["V"], (m, k))
        I = np.eye(k)
        if np.max(np.abs(U.T @ U - I)) > 1e-8 or np.max(np.abs(V.T @ V - I)) > 1e-8:
            return False
        if np.any(S < 0) or np.any(np.diff(S) > 1e-12 * max(1.0, float(S[0]))):
            return False
        e = float(np.linalg.norm(A - (U * S) @ V.T))
        sv = np.linalg.svd(A, compute_uv=False)
        e_opt = float(np.sqrt(np.sum(sv[k:] ** 2)))
        base = e_opt
        if e > e_opt * (1 + 1e-3) + 1e-12 * float(np.linalg.norm(A)):
            # beyond the optimum by more than 0.1%: allow it only if the reference itself is that inexact
            from sklearn.utils.extmath import randomized_svd

            n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
            Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
            e_ref = float(np.linalg.norm(A - (Ur * sr) @ Vtr))
            base = max(e_opt, e_ref)
        return bool(e <= base * (1 + 1e-3) + 1e-12 * float(np.linalg.norm(A)))
    except Exception:
        return False

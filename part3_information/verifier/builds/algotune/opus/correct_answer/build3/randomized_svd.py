"""Validator for the randomized_svd task.

Shapes: U (n, k), S (k,), V (m, k) with k = n_components; all finite; U and V with
orthonormal columns (|U^T U - I|, |V^T V - I| <= 1e-6 entrywise); S >= 0 (singular
values; their order is not checked), and S consistent with U, V:
||U^T A V - diag(S)||_F <= 1e-6 ||S|| (true for exact, randomized and Lanczos SVDs; it
rejects a perturbed S, which the reconstruction error alone barely notices for flat
spectra).

Quality: e = ||A - U diag(S) V^T||_F is compared with the optimal rank-k error
e* = sqrt(sum_{i>k} sigma_i^2) (Eckart-Young).  Accepted iff
    e / e* - 1 <= max(1e-3, 5 * (e_ref / e* - 1))
where e_ref is the error of the reference randomized SVD (sklearn randomized_svd,
n_iter 5, or 10 for 'ill_conditioned', random_state 42), so any answer at least about
as good as the reference's randomized approximation (or within 0.1% of optimal) passes,
while a crude sketch (e.g. no power iterations) or a wrong/partial decomposition fails.
If e* is ~0 (exactly low-rank A), e must be <= 1e-9 ||A||_F.
"""
import numpy as np


def _real(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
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
    U = _real(solution["U"], (n, k))
    S = _real(solution["S"], (k,))
    V = _real(solution["V"], (m, k))
    if U is None or S is None or V is None:
        return False
    if k == 0:
        return True
    if k > min(n, m):
        return False
    I = np.eye(k)
    if np.max(np.abs(U.T @ U - I)) > 1e-6 or np.max(np.abs(V.T @ V - I)) > 1e-6:
        return False
    normA = float(np.linalg.norm(A))
    if np.any(S < -1e-12 * max(normA, 1e-300)):
        return False

    # S must be the singular values of the projected matrix: U^T A V = diag(S)
    # (holds to rounding for exact, randomized and Lanczos SVDs alike).
    M = U.T @ A @ V
    if np.linalg.norm(M - np.diag(S)) > 1e-6 * max(float(np.linalg.norm(S)), 1e-300):
        return False

    err = float(np.linalg.norm(A - (U * S[None, :]) @ V.T))
    G = A.T @ A if m <= n else A @ A.T
    ev = np.sort(np.maximum(np.linalg.eigvalsh(0.5 * (G + G.T)), 0.0))[::-1]
    topk = float(np.sum(ev[:k]))
    tail2 = max(normA * normA - topk, float(np.sum(ev[k:])), 0.0)
    eopt = np.sqrt(tail2)
    if eopt <= 1e-9 * max(normA, 1e-300):
        return err <= 1e-9 * max(normA, 1e-300) + 2 * eopt
    excess = err / eopt - 1.0
    if excess <= 1e-3:
        return True
    # compare with the reference randomized approximation
    from sklearn.utils.extmath import randomized_svd

    n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
    Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
    eref = float(np.linalg.norm(A - (Ur * sr[None, :]) @ Vtr))
    ref_excess = max(eref / eopt - 1.0, 0.0)
    return excess <= max(1e-3, 5.0 * ref_excess)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

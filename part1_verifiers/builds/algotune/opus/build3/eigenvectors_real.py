"""Validator for the eigenvectors_real task.

Accepted: a pair (eigenvalues, eigenvectors) (tuple or list of length 2) where
  * eigenvalues: n finite reals, in descending order, equal to the true eigenvalues of A (sorted descending);
  * eigenvectors: n x n array whose i-th ROW is the unit eigenvector belonging to eigenvalues[i];
  * the rows are orthonormal and every pair satisfies A v_i = lambda_i v_i (small residual).
Any orthonormal basis of a (near-)degenerate eigenspace and any sign of the vectors is accepted.
"""
import numpy as np

VAL_TOL = 1e-9      # |lambda_i - true_i| <= VAL_TOL * ||A||_2
ORTH_TOL = 1e-8     # max |V V^T - I|
RES_TOL = 1e-8      # ||A v_i - lambda_i v_i||_2 <= RES_TOL * ||A||_2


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
        a = a.astype(np.complex128)
    if a.dtype.kind == "c":
        if a.size and not np.all(np.abs(a.imag) <= 1e-12 * max(1.0, float(np.max(np.abs(a.real))))):
            return None
        a = a.real
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    lam = _real_array(solution[0])
    V = _real_array(solution[1])
    if lam is None or V is None:
        return False
    if lam.shape != (n,) or V.shape != (n, n):
        return False
    if n == 0:
        return True

    As = (A + A.T) / 2.0
    true = np.linalg.eigvalsh(As)[::-1]
    scale = max(float(np.max(np.abs(true))), 1e-300)

    # descending order (tiny slack for numerically equal values)
    if np.any(lam[1:] > lam[:-1] + 1e-12 * scale):
        return False
    # eigenvalues equal to the true spectrum
    if np.max(np.abs(lam - true)) > VAL_TOL * scale:
        return False
    # orthonormal rows
    G = V @ V.T
    G[np.diag_indices(n)] -= 1.0
    if np.max(np.abs(G)) > ORTH_TOL:
        return False
    # eigen-pairs: row i of V @ A equals (A v_i)^T because A is symmetric
    R = V @ As - lam[:, None] * V
    res = np.sqrt(np.sum(R * R, axis=1))
    if np.max(res) > RES_TOL * scale:
        return False
    return True

"""Validator for the eigenvectors_real task.

A solution is (eigenvalues, eigenvectors): eigenvalues is a length-n list sorted in descending order,
eigenvectors is an n x n array whose i-th ROW is the unit eigenvector belonging to eigenvalues[i];
the eigenvectors must be orthonormal.
"""
import numbers

import numpy as np

# Tolerances (relative to the size of A); generous for any float64 algorithm, far below real errors.
EIGVAL_RTOL = 1e-7      # |lambda_i - true_i| <= EIGVAL_RTOL * ||A||_2
RESIDUAL_RTOL = 1e-7    # ||A V^T - V^T diag(lambda)||_F <= RESIDUAL_RTOL * ||A||_F
ORTHO_TOL = 1e-7        # ||V V^T - I||_F <= ORTHO_TOL * sqrt(n)


def _real_array(x):
    """Return x as a float64 ndarray, or None if it is not purely real-numeric."""
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    A = _real_array(problem)
    if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    A = 0.5 * (A + A.T)

    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    try:
        if len(solution) != 2:
            return False
        vals_raw, vecs_raw = solution[0], solution[1]
    except Exception:
        return False

    lam = _real_array(vals_raw)
    V = _real_array(vecs_raw)
    if lam is None or V is None:
        return False
    if lam.shape != (n,) or V.shape != (n, n):
        return False
    if not (np.all(np.isfinite(lam)) and np.all(np.isfinite(V))):
        return False
    if n == 0:
        return True

    true = np.linalg.eigvalsh(A)[::-1]            # descending
    norm2 = float(np.max(np.abs(true)))
    normF = float(np.linalg.norm(A))
    tiny = 1e-300

    # 1) eigenvalues: sorted descending (ties within tolerance allowed) and equal to the spectrum
    val_tol = EIGVAL_RTOL * norm2 + 1e-12
    if np.any(lam[:-1] < lam[1:] - val_tol):
        return False
    if np.max(np.abs(lam - true)) > val_tol:
        return False

    # 2) orthonormal rows
    G = V @ V.T
    G[np.diag_indices(n)] -= 1.0
    if not (np.linalg.norm(G) <= ORTHO_TOL * np.sqrt(n)):
        return False

    # 3) eigen-pairs: A v_i = lambda_i v_i for each row v_i
    R = A @ V.T - V.T * lam[None, :]
    if not (np.linalg.norm(R) <= RESIDUAL_RTOL * normF + 1e-12 + tiny):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

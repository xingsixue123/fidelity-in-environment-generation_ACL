"""Validator for the procrustes task.

Solution: {"solution": G} with G orthogonal and G = argmin ||G A - B||_F, i.e. G = U V^T where
B A^T = U S V^T.  G must be orthogonal and agree with the optimal G (up to a tolerance that grows with
the conditioning of the polar factor).
"""
import numbers

import numpy as np

ORTHO_TOL = 1e-7    # ||G^T G - I||_F <= ORTHO_TOL * sqrt(n)
G_TOL = 1e-7        # ||G - G*||_F <= G_TOL * sqrt(n) + COND_TOL * n * kappa
COND_TOL = 1e-12    # kappa = sigma_1 / (sigma_{n-1} + sigma_n) of M = B A^T
OBJ_RTOL = 1e-6     # backstop: ||GA-B||^2 <= f* + OBJ_RTOL * (||A||^2 + ||B||^2)


def _real_array(x):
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
    A = _real_array(problem["A"])
    B = _real_array(problem["B"])
    if A is None or B is None or A.ndim != 2 or A.shape != B.shape:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = _real_array(solution["solution"])
    if G is None or G.shape != (n, n) or not np.all(np.isfinite(G)):
        return False
    if n == 0:
        return True

    # orthogonality
    E = G.T @ G
    E[np.diag_indices(n)] -= 1.0
    if not (np.linalg.norm(E) <= ORTHO_TOL * np.sqrt(n)):
        return False

    M = B @ A.T
    U, s, Vt = np.linalg.svd(M)
    Gstar = U @ Vt
    smax = float(s[0]) if s.size else 0.0
    denom = float(s[-1] + s[-2]) if n >= 2 else float(s[-1])
    kappa = smax / denom if denom > 0 else np.inf

    # objective backstop (also covers ill-conditioned M where G* is not well determined)
    fstar = float(np.sum(A * A) + np.sum(B * B) - 2.0 * np.sum(s))
    f = float(np.linalg.norm(G @ A - B) ** 2)
    scale = float(np.sum(A * A) + np.sum(B * B))
    if not (f <= max(fstar, 0.0) + OBJ_RTOL * scale + 1e-300):
        return False

    tol = G_TOL * np.sqrt(n) + COND_TOL * n * kappa
    if not (np.linalg.norm(G - Gstar) <= tol):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

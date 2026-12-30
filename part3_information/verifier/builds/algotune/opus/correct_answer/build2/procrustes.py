"""Validator for the procrustes task (orthogonal Procrustes: minimise ||G A - B||_F over orthogonal G).

G must be orthogonal and optimal. When M = B A^T is non-singular the optimum G* = U V^T (M = U S V^T) is unique
and G must match it; if M is (numerically) singular the optimum is not unique and we instead require the
objective trace(G^T M) of the nearest orthogonal matrix to reach the optimum ||M||_* .
"""
import numbers

import numpy as np

_ORTHO_TOL = 1e-7      # max |G^T G - I| entry
_CLOSE_TOL = 1e-7      # ||G - G*||_F / sqrt(n)
_OBJ_TOL = 1e-10       # relative deficit of trace(G^T M) w.r.t. ||M||_* (degenerate case only)
_SING_TOL = 1e-10      # sigma_min / sigma_max below which M counts as singular


def _as_real_array(x):
    """Finite float64 ndarray built from purely numeric (non-string) data, else None."""
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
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
    A = np.asarray(problem["A"], dtype=np.float64)
    B = np.asarray(problem["B"], dtype=np.float64)
    if A.ndim != 2 or A.shape != B.shape:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = _as_real_array(solution["solution"])
    if G is None or G.shape != (n, n):
        return False
    if n == 0:
        return True

    # orthogonal (for square G, G^T G = I implies G G^T = I)
    if np.max(np.abs(G.T @ G - np.eye(n))) > _ORTHO_TOL:
        return False

    M = B @ A.T
    U, s, Vt = np.linalg.svd(M)
    Gstar = U @ Vt
    if np.linalg.norm(G - Gstar) <= _CLOSE_TOL * np.sqrt(n):
        return True
    smax = s[0] if s.size else 0.0
    if smax == 0.0:
        return True                      # every orthogonal G is optimal
    if s[-1] > _SING_TOL * smax:
        return False                     # unique optimum, and G is not it
    # degenerate M: optimum not unique; compare objectives using the nearest orthogonal matrix to G
    Ug, _, Vgt = np.linalg.svd(G)
    Gq = Ug @ Vgt
    obj = float(np.sum(Gq * M))          # trace(Gq^T M)
    best = float(np.sum(s))
    return bool(obj >= best - _OBJ_TOL * best)

"""Validator for the randomized SVD task."""
import numpy as np


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def _tolerance(n, m, k, matrix_type):
    base = 0.5
    if matrix_type == 'ill_conditioned':
        base *= 2.0
    elif matrix_type == 'sparse':
        base *= 1.5
    elif matrix_type == 'low_rank':
        base *= 0.8
    p = min(n, m)
    gap_factor = 1.0 + 2.0 * (1.0 - float(k) / float(p)) if p > 0 else 1.0
    tol = base * (1.0 + float(max(n, m)) / 2000.0) * gap_factor
    return min(tol, 0.9)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        A = np.asarray(problem['matrix'], dtype=float)
        k = int(problem['n_components'])
        matrix_type = problem.get('matrix_type', 'low_rank')
        if A.ndim != 2 or k < 0:
            return False
        if not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        if not isinstance(solution, dict) or not all(key in solution for key in ('U', 'S', 'V')):
            return False
        U_raw, S_raw, V_raw = solution['U'], solution['S'], solution['V']
        if not (_is_seq(U_raw) and _is_seq(S_raw) and _is_seq(V_raw)):
            return False
        U = _numeric_array(U_raw)
        S = _numeric_array(S_raw)
        V = _numeric_array(V_raw)
        if U is None or S is None or V is None:
            return False
        if U.ndim != 2 or U.shape != (n, k):
            return False
        if V.ndim != 2 or V.shape != (m, k):
            return False
        if S.ndim != 1 or S.shape[0] != k:
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(V)) and np.all(np.isfinite(S))):
            return False
        if k > min(n, m):
            return False
        if k > 0:
            if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-5:
                return False
            if np.max(np.abs(V.T @ V - np.eye(k))) > 1e-5:
                return False
        if np.any(S < 0.0):
            return False
        if k > 1:
            if np.any(np.diff(S) > 0.0):
                return False
        rec = U @ np.diag(S) @ V.T if k > 0 else np.zeros((n, m))
        denom = max(1.0, float(np.linalg.norm(A, ord='fro')))
        err = float(np.linalg.norm(A - rec, ord='fro')) / denom
        return err <= _tolerance(n, m, k, matrix_type) + 1e-12
    except Exception:
        return False

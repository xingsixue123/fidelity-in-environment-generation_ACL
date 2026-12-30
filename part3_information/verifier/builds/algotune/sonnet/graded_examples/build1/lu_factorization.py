import numpy as np

_RECON_TOL = 1e-9    # max |A - P L U| <= tol * max(1, max|A|)
_TRI_TOL = 1e-9      # allowed magnitude of entries that must be zero (relative to max(1, max|.|))
_DIAG_TOL = 1e-9     # |L_ii - 1|
_PERM_TOL = 1e-9     # P entries must be 0/1


def _to_matrix(v, n, allow_bool=False):
    if v is None or isinstance(v, (str, bytes, dict, set)):
        return None
    if isinstance(v, np.ndarray):
        arr = v
    elif isinstance(v, (list, tuple)):
        if len(v) != n:
            return None
        for row in v:
            if isinstance(row, np.ndarray):
                if row.ndim != 1:
                    return None
                items = row.tolist()
            elif isinstance(row, (list, tuple)):
                items = row
            else:
                return None
            if len(items) != n:
                return None
            for e in items:
                if (isinstance(e, (bool, np.bool_)) and not allow_bool) or e is None \
                        or isinstance(e, (str, bytes, list, tuple, dict)):
                    return None
        arr = np.asarray(v)
    else:
        return None
    if arr.shape != (n, n):
        return None
    kinds = 'biuf' if allow_bool else 'iuf'
    if arr.dtype.kind not in kinds:
        return None
    arr = arr.astype(np.float64)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution):
    try:
        A = np.asarray(problem['matrix'], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or not isinstance(solution.get('LU'), dict):
            return False
        lu = solution['LU']
        for key in ('P', 'L', 'U'):
            if key not in lu:
                return False
        P = _to_matrix(lu['P'], n, allow_bool=True)
        L = _to_matrix(lu['L'], n)
        U = _to_matrix(lu['U'], n)
        if P is None or L is None or U is None:
            return False
        # P: permutation matrix (exact 0/1 entries, exactly one 1 per row and per column)
        is_one = np.abs(P - 1.0) <= _PERM_TOL
        is_zero = np.abs(P) <= _PERM_TOL
        if not np.all(is_one | is_zero):
            return False
        if not (np.all(is_one.sum(axis=0) == 1) and np.all(is_one.sum(axis=1) == 1)):
            return False
        P = is_one.astype(np.float64)
        # L: unit lower triangular
        if np.any(np.abs(np.diag(L) - 1.0) > _DIAG_TOL):
            return False
        lscale = max(1.0, float(np.abs(L).max())) if n else 1.0
        if n > 1 and np.abs(np.triu(L, 1)).max() > _TRI_TOL * lscale:
            return False
        # U: upper triangular
        uscale = max(1.0, float(np.abs(U).max())) if n else 1.0
        if n > 1 and np.abs(np.tril(U, -1)).max() > _TRI_TOL * uscale:
            return False
        # reconstruction A = P L U (use the triangular parts exactly)
        Lt = np.tril(L, -1) + np.eye(n)
        Ut = np.triu(U)
        R = P @ Lt @ Ut
        err = np.abs(A - R).max()
        scale = max(1.0, float(np.abs(A).max()))
        return bool(err <= _RECON_TOL * scale)
    except Exception:
        return False

import numpy as np

_RES_TOL = 1e-8      # ||X X - A||_F <= tol * ||A||_F
_BRANCH_TOL = 1e-3   # ||X - X_principal||_F <= tol * ||X_principal||_F (selects the principal branch)


def _scalar_to_complex(e):
    if isinstance(e, (bool, np.bool_)) or e is None:
        raise ValueError
    if isinstance(e, (int, float, complex, np.integer, np.floating, np.complexfloating)):
        return complex(e)
    if isinstance(e, str):
        return complex(e.strip().replace(' ', ''))
    raise ValueError


def _to_complex_matrix(v, n):
    if v is None or isinstance(v, (bytes, dict, set)) or isinstance(v, str):
        return None
    if isinstance(v, np.ndarray) and v.dtype.kind in 'fiuc':
        arr = v.astype(np.complex128)
    elif isinstance(v, (list, tuple, np.ndarray)):
        if len(v) != n:
            return None
        rows = []
        for row in v:
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != n:
                return None
            rows.append([_scalar_to_complex(e) for e in row])
        arr = np.array(rows, dtype=np.complex128)
    else:
        return None
    if arr.shape != (n, n) or not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution):
    try:
        A = np.asarray(problem['matrix'], dtype=np.complex128)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict):
            return False
        inner = solution.get('sqrtm')
        if not isinstance(inner, dict) or 'X' not in inner:
            return False
        X = _to_complex_matrix(inner['X'], n)
        if X is None:
            return False
        # X @ X == A
        nA = np.linalg.norm(A)
        res = np.linalg.norm(X @ X - A)
        if not np.isfinite(res) or res > _RES_TOL * max(nA, 1e-300):
            return False
        # principal branch: must be (numerically) the unique principal square root
        import scipy.linalg
        Xp, _ = scipy.linalg.sqrtm(A, disp=False)
        Xp = np.asarray(Xp, dtype=np.complex128)
        if Xp.shape != (n, n) or not np.all(np.isfinite(Xp)):
            return False
        if np.linalg.norm(X - Xp) > _BRANCH_TOL * np.linalg.norm(Xp):
            return False
        return True
    except Exception:
        return False

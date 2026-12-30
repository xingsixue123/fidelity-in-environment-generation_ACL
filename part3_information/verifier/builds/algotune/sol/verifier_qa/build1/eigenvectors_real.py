import numpy as np

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (bytes, int, float, bool, np.generic)):
        return True
    if type(x) is np.ndarray:
        if x.dtype.kind == 'O':
            ident = id(x)
            if ident in seen:
                return False
            seen.add(ident)
            try:
                return all(_plain(v, seen) for v in x.flat)
            finally:
                seen.remove(ident)
        return x.dtype.kind in 'biuf'
    if type(x) not in (dict, list, tuple):
        return False
    ident = id(x)
    if ident in seen:
        return False
    seen.add(ident)
    try:
        if type(x) is dict:
            return all(type(k) is str and _plain(v, seen) for k, v in x.items())
        return all(_plain(v, seen) for v in x)
    finally:
        seen.remove(ident)

def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution): return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals, rows = solution
        if not isinstance(vals, list) or not isinstance(rows, list) or not all(isinstance(r, list) for r in rows):
            return False
        A = np.asarray(problem, dtype=float)
        n = A.shape[0]
        w = np.asarray(vals, dtype=float)
        V = np.asarray(rows, dtype=float)
        if w.shape != (n,) or V.shape != (n,n) or not (np.isfinite(w).all() and np.isfinite(V).all()):
            return False
        if np.any(np.diff(w) > 1e-8):
            return False
        scale = max(1e-12, np.linalg.norm(A, 'fro'))
        if np.linalg.norm(V @ A - w[:,None]*V, 'fro') / scale > 1e-6:
            return False
        return bool(np.allclose(V @ V.T, np.eye(n), atol=1e-6, rtol=0))
    except Exception:
        return False

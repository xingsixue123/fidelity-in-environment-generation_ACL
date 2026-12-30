"""Standalone solution validator; see DECISIONS.md for the acceptance contract."""
import numpy as np

# Only materialized, ordinary data may enter NumPy conversion. In particular,
# do not execute a submitted object's __array__, __float__, or iterator hooks.
_SCALARS = {int, float, complex, bool, str, bytes, type(None)}
_SCALARS.update(t for t in np.sctypeDict.values() if isinstance(t, type))

def _plain(x):
    t = type(x)
    if t in _SCALARS:
        return True
    if t is np.ndarray:
        return x.dtype.kind in 'biufcUS' or (x.dtype.kind == 'O' and all(_plain(v) for v in x.flat))
    if t in (list, tuple):
        return all(_plain(v) for v in x)
    if t is dict:
        return all(type(k) is str and _plain(v) for k, v in x.items())
    return False

def _array(x, *, complex_ok=False, nonfinite=False):
    a = np.asarray(x)
    if a.dtype.kind == 'O':
        allowed = (int, float, bool, complex) if complex_ok else (int, float, bool)
        if not all(type(v) in allowed or (type(v) in _SCALARS and isinstance(v, np.number)
                   and (complex_ok or not np.iscomplexobj(v))) for v in a.flat):
            raise ValueError('non-numeric entries')
    elif a.dtype.kind not in ('biufcUS' if complex_ok else 'biuf'):
        raise ValueError('non-numeric entries')
    a = np.asarray(a, dtype=complex if complex_ok else float)
    if not nonfinite and not np.isfinite(a).all():
        raise ValueError('non-finite entries')
    return a

def _guard(check):
    def is_solution(problem, solution) -> bool:
        try:
            if not _plain(solution):
                return False
            with np.errstate(all='ignore'):
                return bool(check(problem, solution))
        except Exception:
            return False
    return is_solution

@_guard
def is_solution(problem, solution) -> bool:
    A = np.asarray(problem['matrix'], dtype=float)
    n, m = A.shape
    k = problem['n_components']
    U, S, V = (_array(solution[key]) for key in ('U','S','V'))
    if U.shape != (n,k) or S.shape != (k,) or V.shape != (m,k):
        return False
    if np.any(S < 0) or np.any(np.diff(S) > 0):
        return False
    if not (np.allclose(U.T @ U, np.eye(k), rtol=0, atol=1e-5)
            and np.allclose(V.T @ V, np.eye(k), rtol=0, atol=1e-5)):
        return False
    factor = {'ill_conditioned':2, 'sparse':1.5, 'low_rank':0.8}.get(problem.get('matrix_type'),1)
    tol = min(0.9, 0.5 * factor * (1+max(n,m)/2000) * (1+2*(1-k/min(n,m))))
    error = np.linalg.norm(A-(U*S) @ V.T, 'fro') / max(1, np.linalg.norm(A,'fro'))
    return np.isfinite(error) and error <= tol

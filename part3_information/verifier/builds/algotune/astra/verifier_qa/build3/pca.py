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
    X = np.asarray(problem['X'], dtype=float)
    k = problem['n_components']
    V = _array(solution)
    if V.shape != (k,X.shape[1]) or not np.allclose(V @ V.T, np.eye(k), rtol=1e-4, atol=1e-5):
        return False
    X = X-X.mean(axis=0)
    eig, basis = np.linalg.eigh(X.T @ X)
    # Include a whole tied eigenspace at the selection boundary.
    eps = 1e-10 * max(1, abs(eig[-1]))
    top = basis[:, eig >= eig[-k]-eps]
    alignment = np.sum((V @ top)**2, axis=1)
    captured = np.sum((X @ V.T)**2)
    optimal = eig[-k:].sum()
    return (np.allclose(alignment, 1, rtol=1e-4, atol=1e-5)
            and np.isclose(captured, optimal, rtol=1e-4, atol=1e-5))

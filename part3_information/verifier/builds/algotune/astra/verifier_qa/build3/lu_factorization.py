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
    n = len(A)
    factors = solution['LU']
    P, L, U = (_array(factors[k]) for k in ('P','L','U'))
    if any(x.shape != (n,n) for x in (P,L,U)):
        return False
    perm = np.rint(P)
    if not (np.all(np.abs(P-perm) <= 1e-8) and np.all((perm==0)|(perm==1))
            and np.all(perm.sum(axis=0)==1) and np.all(perm.sum(axis=1)==1)):
        return False
    return (np.all(np.abs(np.triu(L,1)) <= 1e-8)
            and np.all(np.abs(np.tril(U,-1)) <= 1e-8)
            and np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-6))

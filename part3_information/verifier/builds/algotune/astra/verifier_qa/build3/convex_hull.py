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
    P = np.asarray(problem['points'], dtype=float)
    raw = _array(solution['hull_vertices'])
    H = _array(solution['hull_points'])
    if raw.ndim != 1 or len(raw)<3 or np.any(raw != np.floor(raw)):
        return False
    if np.any(raw<0) or np.any(raw>=len(P)):
        return False
    ids = raw.astype(np.intp)
    if len(np.unique(ids))!=len(ids) or H.shape!=(len(ids),2):
        return False
    if not np.allclose(H,P[ids],rtol=1e-5,atol=1e-6):
        return False
    if len(np.unique(H,axis=0)) != len(H):
        return False
    E = np.roll(H,-1,axis=0)-H
    next_E = np.roll(E,-1,axis=0)
    cross = E[:,0]*next_E[:,1]-E[:,1]*next_E[:,0]
    if np.any(cross<0):
        return False
    # Positive area and one winding prevent collinear/backtracking and star polygons.
    area = np.sum(H[:,0]*np.roll(H[:,1],-1)-H[:,1]*np.roll(H[:,0],-1))
    winding = np.arctan2(cross,np.sum(E*next_E,axis=1)).sum()
    if area<=0 or not np.isclose(winding,2*np.pi,rtol=0,atol=1e-7):
        return False
    for p,e in zip(H,E):
        delta = P-p
        if np.any(e[0]*delta[:,1]-e[1]*delta[:,0] < -1e-9):
            return False
    return True

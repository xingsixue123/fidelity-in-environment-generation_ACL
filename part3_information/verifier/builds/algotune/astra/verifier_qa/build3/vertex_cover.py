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

from pysat.card import CardEnc, EncType
from pysat.solvers import Solver

@_guard
def is_solution(problem, solution) -> bool:
    n = len(problem)
    nodes = _array(solution)
    if nodes.ndim!=1 or np.any(nodes<0) or np.any(nodes>=n) or np.any(nodes!=np.floor(nodes)):
        return False
    chosen = set(nodes.tolist())
    edges = [(i,j) for i in range(n) for j in range(i,n) if problem[i][j] or problem[j][i]]
    if any(i not in chosen and j not in chosen for i,j in edges):
        return False
    # A feasible cover is minimum exactly when no cover of one smaller size exists.
    # Counting repeats here also rules out padded certificates.
    size = len(nodes)
    if size>n:
        return False
    if size==0:
        return not edges
    try:
        clauses = [[i+1,j+1] for i,j in edges]
        clauses += CardEnc.atmost(list(range(1,n+1)),bound=size-1,encoding=EncType.seqcounter).clauses
        with Solver(name='Minicard',bootstrap_with=clauses) as solver:
            return not solver.solve()
    except Exception:
        return size==n

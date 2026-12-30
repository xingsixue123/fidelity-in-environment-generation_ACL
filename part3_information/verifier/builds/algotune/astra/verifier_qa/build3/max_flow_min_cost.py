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

import networkx as nx

@_guard
def is_solution(problem, solution) -> bool:
    C, W = (np.asarray(problem[key], dtype=float) for key in ('capacity','cost'))
    F = _array(solution)
    if F.shape != C.shape:
        return False
    eps = 1e-5
    s,t = problem['s'],problem['t']
    if np.any(F < -eps) or np.any(F > C+eps) or np.any(np.abs(np.diag(F))>eps):
        return False
    if np.any((F>eps)&(F.T>eps)):
        return False
    balance = F.sum(axis=1)-F.sum(axis=0)
    internal = np.ones(len(C),dtype=bool)
    internal[[s,t]] = False
    if np.any(np.abs(balance[internal])>eps) or abs(balance[s]+balance[t])>eps:
        return False
    G = nx.DiGraph()
    G.add_nodes_from(range(len(C)))
    for i,j in zip(*np.nonzero(C>0)):
        G.add_edge(int(i),int(j),capacity=problem['capacity'][i][j],weight=problem['cost'][i][j])
    ref = nx.max_flow_min_cost(G,s,t)
    ref_flow = sum(ref[s].values()) - sum(row.get(s,0) for row in ref.values())
    ref_cost = nx.cost_of_flow(G,ref)
    cost = np.sum(F*W)
    return np.isfinite(cost) and balance[s]>=ref_flow-eps and cost<=ref_cost+eps

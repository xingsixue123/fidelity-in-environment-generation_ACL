import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver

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
        if not isinstance(solution,list):return False
        A=np.asarray(problem); n=len(A)
        if any(not isinstance(i,(int,float,np.integer,np.floating)) or not np.isfinite(i) or i<0 or i>=n for i in solution):return False
        selected=set(solution)
        for i in range(n):
            for j in range(i+1,n):
                if A[i,j] and i not in selected and j not in selected:return False
        edges=[[i+1,j+1] for i in range(n) for j in range(i+1,n) if A[i,j]]
        try:
            bound=len(solution)-1
            if bound<0:return True
            card=CardEnc.atmost(lits=list(range(1,n+1)),bound=bound,encoding=EncType.seqcounter)
            with Solver(name='Minicard') as sat:
                sat.append_formula(edges);sat.append_formula(card.clauses)
                return not sat.solve()
        except Exception:
            return len(solution)==n
    except Exception:return False

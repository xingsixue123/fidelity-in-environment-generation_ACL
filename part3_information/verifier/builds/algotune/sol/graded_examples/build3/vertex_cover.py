import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver
import functools

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

def integers(x, shape=None):
    a = np.asarray(x)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if a.dtype.kind not in 'iu':
        raise ValueError("not integers")
    return a.astype(np.int64)

@safe
def is_solution(problem, solution):
    A=np.asarray(problem)
    n=len(A)
    selected=integers(solution)
    if selected.ndim!=1 or len(set(selected.tolist()))!=len(selected) or np.any((selected<0)|(selected>=n)):
        return False
    mask=np.zeros(n,dtype=bool)
    mask[selected]=True
    edges=[(i,j) for i in range(n) for j in range(i+1,n) if A[i,j]]
    if any(not(mask[i] or mask[j]) for i,j in edges):
        return False
    if len(selected)==0:
        return True
    cnf=[(i+1,j+1) for i,j in edges]
    card=CardEnc.atmost(lits=list(range(1,n+1)),bound=len(selected)-1,encoding=EncType.seqcounter)
    with Solver(name='Minicard',bootstrap_with=cnf) as solver:
        solver.append_formula(card.clauses)
        return not solver.solve()

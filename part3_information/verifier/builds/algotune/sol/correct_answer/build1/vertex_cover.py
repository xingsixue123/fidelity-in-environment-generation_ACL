import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver

def is_solution(problem, solution) -> bool:
    try:
        A=np.asarray(problem)
        n=len(A)
        ids=np.asarray(solution)
        if ids.ndim!=1 or ids.dtype.kind not in 'iu' or np.any(ids<0) or np.any(ids>=n) or len(set(ids.tolist()))!=len(ids):
            return False
        cover=set(map(int,ids))
        edges=[(i,j) for i in range(n) for j in range(i+1,n) if A[i,j]]
        if any(i not in cover and j not in cover for i,j in edges):
            return False
        k=len(cover)-1
        if k<0:
            return True
        clauses=[[i+1,j+1] for i,j in edges]
        clauses += CardEnc.atmost(lits=list(range(1,n+1)),bound=k,encoding=EncType.seqcounter).clauses
        with Solver(name='Minicard',bootstrap_with=clauses) as solver:
            return not solver.solve()
    except Exception:
        return False

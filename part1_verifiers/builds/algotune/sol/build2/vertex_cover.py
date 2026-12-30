import numpy as np
from pysat.card import CardEnc, EncType
from pysat.solvers import Solver

def is_solution(problem, solution) -> bool:
    try:
        A=np.asarray(problem)
        n=len(A)
        v=np.asarray(solution)
        if v.ndim!=1 or v.dtype.kind not in 'iu' or np.any(v<0) or np.any(v>=n) or len(set(v.tolist()))!=len(v):
            return False
        selected=set(v.tolist())
        edges=[(i,j) for i in range(n) for j in range(i+1,n) if A[i,j]]
        if any(i not in selected and j not in selected for i,j in edges):
            return False
        if len(selected)==0:
            return True
        cnf=[[i+1,j+1] for i,j in edges]
        cnf.extend(CardEnc.atmost(lits=list(range(1,n+1)),bound=len(selected)-1,encoding=EncType.seqcounter).clauses)
        with Solver(name='Minicard',bootstrap_with=cnf) as solver:
            return not solver.solve()
    except Exception:
        return False

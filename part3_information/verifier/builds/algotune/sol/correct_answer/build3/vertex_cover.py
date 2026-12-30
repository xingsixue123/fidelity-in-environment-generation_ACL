from pysat.card import CardEnc, EncType
from pysat.solvers import Solver
import numpy as np
from numbers import Integral

def is_solution(problem, solution) -> bool:
    try:
        n=len(problem)
        if not isinstance(solution,(list,tuple,np.ndarray)) or any(not isinstance(x,Integral) or isinstance(x,(bool,np.bool_)) or x<0 or x>=n for x in solution) or len(set(solution))!=len(solution): return False
        chosen=set(solution); edges=[(i,j) for i in range(n) for j in range(i+1,n) if problem[i][j]]
        if any(i not in chosen and j not in chosen for i,j in edges): return False
        k=len(solution)
        if k==0: return True
        cnf=CardEnc.atmost(lits=list(range(1,n+1)),bound=k-1,top_id=n,encoding=EncType.seqcounter)
        with Solver(name='Minicard') as solver:
            for i,j in edges: solver.add_clause([i+1,j+1])
            solver.append_formula(cnf.clauses)
            return not solver.solve()
    except Exception: return False

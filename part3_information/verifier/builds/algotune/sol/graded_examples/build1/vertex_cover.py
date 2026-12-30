
import numpy as np
from pysat.formula import CNF
from pysat.card import CardEnc,EncType
from pysat.solvers import Solver
def _check(problem,solution):
    n=len(problem)
    if not isinstance(solution,(list,tuple,np.ndarray)): return False
    if any(isinstance(i,(bool,np.bool_)) or not isinstance(i,(int,np.integer)) or i<0 or i>=n for i in solution): return False
    sel=set(solution)
    if len(sel)!=len(solution): return False
    edges=[(i,j) for i in range(n) for j in range(i+1,n) if problem[i][j]]
    if any(i not in sel and j not in sel for i,j in edges): return False
    if not sel: return True
    cnf=CNF(); cnf.extend([[i+1,j+1] for i,j in edges])
    cnf.extend(CardEnc.atmost(lits=list(range(1,n+1)),bound=len(sel)-1,encoding=EncType.seqcounter).clauses)
    with Solver(name='Minicard',bootstrap_with=cnf.clauses) as solver: return not solver.solve()

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

import numpy as np
from pysat.card import CardEnc,EncType
from pysat.solvers import Solver

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution): return False
        A=np.asarray(problem);n=len(A)
        if not isinstance(solution,(list,tuple,np.ndarray)):return False
        chosen=[]
        for x in solution:
            if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,np.integer)) or not 0<=int(x)<n:return False
            chosen.append(int(x))
        if len(set(chosen))!=len(chosen):return False
        selected=set(chosen);edges=[(i,j) for i in range(n) for j in range(i+1,n) if A[i,j]]
        if any(i not in selected and j not in selected for i,j in edges):return False
        if not chosen:return True
        with Solver(name='Minicard') as solver:
            solver.append_formula([[i+1,j+1] for i,j in edges])
            solver.append_formula(CardEnc.atmost(lits=list(range(1,n+1)),bound=len(chosen)-1,encoding=EncType.seqcounter).clauses)
            return not solver.solve()
    except BaseException:return False

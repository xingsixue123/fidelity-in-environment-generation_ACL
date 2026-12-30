from ortools.sat.python import cp_model
import numpy as np
from numbers import Integral

def is_solution(problem, solution) -> bool:
    try:
        n=len(problem)
        if not isinstance(solution,(list,tuple,np.ndarray)) or len(solution)!=n+1 or any(not isinstance(x,Integral) or isinstance(x,(bool,np.bool_)) for x in solution): return False
        if solution[0]!=0 or solution[-1]!=0 or set(solution[:-1])!=set(range(n)): return False
        cost=sum(problem[solution[i]][solution[i+1]] for i in range(n))
        model=cp_model.CpModel(); x={(i,j):model.NewBoolVar(f'x_{i}_{j}') for i in range(n) for j in range(n) if i!=j}
        model.AddCircuit([(i,j,v) for (i,j),v in x.items()]); model.Minimize(sum(problem[i][j]*v for (i,j),v in x.items()))
        solver=cp_model.CpSolver(); solver.parameters.num_search_workers=1
        status=solver.Solve(model)
        return status==cp_model.OPTIMAL and cost==round(solver.ObjectiveValue())
    except Exception: return False

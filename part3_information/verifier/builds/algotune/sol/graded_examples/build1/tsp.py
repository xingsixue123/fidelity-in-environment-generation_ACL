
import numpy as np
from ortools.sat.python import cp_model
def _check(problem,solution):
    n=len(problem)
    if not isinstance(solution,(list,tuple,np.ndarray)) or len(solution)!=n+1: return False
    if any(isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,np.integer)) or v<0 or v>=n for v in solution): return False
    if solution[0]!=0 or solution[-1]!=0 or set(solution[:-1])!=set(range(n)): return False
    cost=sum(problem[solution[i]][solution[i+1]] for i in range(n))
    model=cp_model.CpModel(); arcs={(i,j):model.NewBoolVar(f'e{i}_{j}') for i in range(n) for j in range(n) if i!=j}
    model.AddCircuit([(i,j,b) for (i,j),b in arcs.items()]); model.Minimize(sum(problem[i][j]*b for (i,j),b in arcs.items()))
    solver=cp_model.CpSolver(); solver.parameters.num_search_workers=8
    if solver.Solve(model)!=cp_model.OPTIMAL: return False
    return cost==round(solver.ObjectiveValue())

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

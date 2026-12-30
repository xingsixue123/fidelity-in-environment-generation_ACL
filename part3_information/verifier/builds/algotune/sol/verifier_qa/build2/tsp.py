import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        D=np.asarray(problem)
        n=len(D)
        if not isinstance(solution,(list,tuple,np.ndarray)) or len(solution)!=n+1:
            return False
        if any(not isinstance(x,(int,np.integer)) or isinstance(x,(bool,np.bool_)) for x in solution):
            return False
        tour=list(solution)
        if tour[0]!=0 or tour[-1]!=0 or sorted(tour[:-1])!=list(range(n)):
            return False
        if any(D[tour[i],tour[i+1]]<=0 for i in range(n)):
            return False
        cost=sum(int(D[tour[i],tour[i+1]]) for i in range(n))
        model=cp_model.CpModel()
        x={(i,j):model.NewBoolVar(f'x_{i}_{j}') for i in range(n) for j in range(n) if i!=j}
        model.AddCircuit([(i,j,v) for (i,j),v in x.items()])
        model.Minimize(sum(int(D[i,j])*v for (i,j),v in x.items()))
        solver=cp_model.CpSolver()
        solver.parameters.num_search_workers=1
        status=solver.Solve(model)
        return status==cp_model.OPTIMAL and cost <= solver.ObjectiveValue()+1e-8
    except Exception:
        return False

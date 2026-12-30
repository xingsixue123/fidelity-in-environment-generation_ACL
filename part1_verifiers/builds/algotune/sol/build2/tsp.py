import numpy as np
from ortools.sat.python import cp_model

def is_solution(problem, solution) -> bool:
    try:
        D=np.asarray(problem)
        tour=np.asarray(solution)
        n=len(D)
        if tour.shape!=(n+1,) or tour.dtype.kind not in 'iu' or tour[0]!=0 or tour[-1]!=0 or set(tour[:-1].tolist())!=set(range(n)):
            return False
        cost=int(sum(D[int(tour[i]),int(tour[i+1])] for i in range(n)))
        model=cp_model.CpModel()
        arcs={(i,j):model.NewBoolVar(f'e{i}_{j}') for i in range(n) for j in range(n) if i!=j}
        model.AddCircuit([(i,j,v) for (i,j),v in arcs.items()])
        obj=sum(int(D[i,j])*v for (i,j),v in arcs.items())
        model.Add(obj<=cost-1)
        solver=cp_model.CpSolver(); solver.parameters.num_search_workers=1
        return solver.Solve(model)==cp_model.INFEASIBLE
    except Exception:
        return False

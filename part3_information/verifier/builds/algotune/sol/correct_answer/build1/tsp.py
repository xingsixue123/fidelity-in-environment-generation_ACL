import numpy as np
from ortools.sat.python import cp_model

def is_solution(problem, solution) -> bool:
    try:
        D=np.asarray(problem)
        n=len(D)
        path=np.asarray(solution)
        if path.shape!=(n+1,) or path.dtype.kind not in 'iu' or path[0]!=0 or path[-1]!=0 or set(path[:-1].tolist())!=set(range(n)):
            return False
        cost=sum(int(D[path[i],path[i+1]]) for i in range(n))
        if n<=17:
            prev={(1<<j,j):int(D[0,j]) for j in range(1,n)}
            for size in range(2,n):
                curr={}
                for (mask,j),val in prev.items():
                    for q in range(1,n):
                        if not mask & (1<<q):
                            key=(mask|(1<<q),q)
                            z=val+int(D[j,q])
                            if z<curr.get(key,10**18): curr[key]=z
                prev=curr
            optimum=min(v+int(D[j,0]) for (mask,j),v in prev.items()) if n>1 else 0
        else:
            model=cp_model.CpModel()
            x={(i,j):model.NewBoolVar(f'x{i}_{j}') for i in range(n) for j in range(n) if i!=j}
            model.AddCircuit([(i,j,var) for (i,j),var in x.items()])
            model.Minimize(sum(int(D[i,j])*var for (i,j),var in x.items()))
            solver=cp_model.CpSolver(); solver.parameters.num_search_workers=1
            status=solver.Solve(model)
            if status!=cp_model.OPTIMAL: return False
            optimum=solver.ObjectiveValue()
        return cost==optimum
    except Exception:
        return False

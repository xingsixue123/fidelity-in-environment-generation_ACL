import numpy as np
from ortools.sat.python import cp_model

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (bytes, int, float, bool, np.generic)):
        return True
    if type(x) is np.ndarray:
        if x.dtype.kind == 'O':
            ident = id(x)
            if ident in seen:
                return False
            seen.add(ident)
            try:
                return all(_plain(v, seen) for v in x.flat)
            finally:
                seen.remove(ident)
        return x.dtype.kind in 'biuf'
    if type(x) not in (dict, list, tuple):
        return False
    ident = id(x)
    if ident in seen:
        return False
    seen.add(ident)
    try:
        if type(x) is dict:
            return all(type(k) is str and _plain(v, seen) for k, v in x.items())
        return all(_plain(v, seen) for v in x)
    finally:
        seen.remove(ident)

def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution): return False
        n=len(problem)
        if not isinstance(solution,list) or len(solution)!=n+1:return False
        if any(not isinstance(i,(int,np.integer)) or isinstance(i,(bool,np.bool_)) for i in solution):return False
        if solution[0]!=0 or solution[-1]!=0 or set(solution[:-1])!=set(range(n)):return False
        if any(problem[solution[i]][solution[i+1]]<=0 for i in range(n)):return False
        cost=sum(problem[solution[i]][solution[i+1]] for i in range(n))
        model=cp_model.CpModel()
        x={(i,j):model.NewBoolVar(f'x_{i}_{j}') for i in range(n) for j in range(n) if i!=j}
        model.AddCircuit([(i,j,v) for (i,j),v in x.items()])
        model.Minimize(sum(problem[i][j]*v for (i,j),v in x.items()))
        solver=cp_model.CpSolver();solver.parameters.num_search_workers=1
        solver.parameters.log_search_progress=False
        status=solver.Solve(model)
        if status!=cp_model.OPTIMAL:return False
        return cost<=solver.ObjectiveValue()+1e-8
    except Exception:return False

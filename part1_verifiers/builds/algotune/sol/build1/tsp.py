from ortools.sat.python import cp_model
import numpy as np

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
        D=np.asarray(problem);n=len(D)
        if not isinstance(solution,(list,tuple,np.ndarray)) or len(solution)!=n+1:return False
        route=[]
        for x in solution:
            if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,np.integer)):return False
            route.append(int(x))
        if route[0]!=route[-1] or sorted(route[:-1])!=list(range(n)):return False
        cost=sum(int(D[route[i],route[i+1]]) for i in range(n))
        model=cp_model.CpModel();x={(i,j):model.NewBoolVar(f'e{i}_{j}') for i in range(n) for j in range(n) if i!=j}
        model.AddCircuit([(i,j,var) for (i,j),var in x.items()]);model.Minimize(sum(int(D[i,j])*var for (i,j),var in x.items()))
        solver=cp_model.CpSolver();solver.parameters.num_search_workers=1
        status=solver.Solve(model)
        return status==cp_model.OPTIMAL and cost==round(solver.ObjectiveValue())
    except BaseException:return False

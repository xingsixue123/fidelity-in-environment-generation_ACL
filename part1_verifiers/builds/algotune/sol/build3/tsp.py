import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=int)
        path = np.asarray(solution)
        n = len(A)
        if path.shape != (n+1,) or path.dtype.kind not in 'iu' or path[0] != path[-1]:
            return False
        if set(path[:-1].tolist()) != set(range(n)) or len(set(path[:-1].tolist())) != n:
            return False
        cost = sum(int(A[path[i], path[i+1]]) for i in range(n))
        model = cp_model.CpModel()
        arcs = {(i,j): model.NewBoolVar(f'a{i}_{j}') for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i,j,v) for (i,j), v in arcs.items()])
        model.Minimize(sum(int(A[i,j])*v for (i,j), v in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        return bool(status == cp_model.OPTIMAL and cost == round(solver.ObjectiveValue()))
    except Exception:
        return False

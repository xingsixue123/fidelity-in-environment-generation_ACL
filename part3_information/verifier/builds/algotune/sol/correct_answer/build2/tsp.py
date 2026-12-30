import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        dist = np.asarray(problem, dtype=float)
        path = np.asarray(solution)
        n = len(dist)
        if path.shape != (n + 1,):
            return False
        if path.dtype.kind not in 'iu':
            if path.dtype.kind != 'O' or not all(isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)) for v in path.flat):
                return False
            path = path.astype(int)
        if path[0] != path[-1] or sorted(path[:-1].tolist()) != list(range(n)):
            return False
        cost = sum(dist[path[i], path[i + 1]] for i in range(n))
        model = cp_model.CpModel()
        arcs = {(i, j): model.NewBoolVar(f'a_{i}_{j}') for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, v) for (i, j), v in arcs.items()])
        model.Minimize(sum(int(dist[i, j]) * v for (i, j), v in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        return bool(status == cp_model.OPTIMAL and cost <= solver.ObjectiveValue() + 1e-7)
    except BaseException:
        return False

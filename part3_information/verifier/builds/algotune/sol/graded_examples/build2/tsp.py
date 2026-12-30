import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        dist = np.asarray(problem, dtype=int)
        n = len(dist)
        route = list(solution)
        if len(route) != n + 1 or any(not isinstance(v, (int, np.integer)) or isinstance(v, (bool, np.bool_)) for v in route):
            return False
        if route[0] != route[-1] or set(route[:-1]) != set(range(n)):
            return False
        cost = sum(int(dist[route[i], route[i+1]]) for i in range(n))
        model = cp_model.CpModel()
        x = {(i, j): model.NewBoolVar(f'e{i}_{j}') for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, var) for (i, j), var in x.items()])
        model.Add(sum(int(dist[i, j]) * var for (i, j), var in x.items()) <= cost - 1)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 8
        return solver.Solve(model) == cp_model.INFEASIBLE
    except Exception:
        return False

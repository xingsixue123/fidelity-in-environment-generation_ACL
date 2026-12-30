import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        n = len(distances)
        raw = np.asarray(solution)
        if distances.shape != (n, n) or raw.shape != (n + 1,):
            return False
        if not np.issubdtype(raw.dtype, np.integer) or np.issubdtype(raw.dtype, np.bool_):
            return False
        tour = raw.astype(np.int64).tolist()
        if tour[0] != 0 or tour[-1] != 0 or sorted(tour[:-1]) != list(range(n)):
            return False
        actual = sum(float(distances[tour[i], tour[i + 1]]) for i in range(n))
        model = cp_model.CpModel()
        arcs = {(i, j): model.NewBoolVar(f"x_{i}_{j}")
                for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
        model.Minimize(sum(int(problem[i][j]) * variable for (i, j), variable in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 42
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return bool(actual <= solver.ObjectiveValue() + 1e-7)
    except Exception:
        return False

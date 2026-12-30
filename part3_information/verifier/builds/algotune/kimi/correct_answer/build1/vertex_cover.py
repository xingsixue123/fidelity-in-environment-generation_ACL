import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        n = len(adjacency)
        raw = np.asarray(solution)
        if adjacency.shape != (n, n) or raw.ndim != 1:
            return False
        if raw.size == 0:
            raw = np.asarray([], dtype=np.int64)
        if not np.issubdtype(raw.dtype, np.integer) or np.issubdtype(raw.dtype, np.bool_):
            return False
        selected = raw.astype(np.int64).tolist()
        if len(set(selected)) != len(selected) or any(i < 0 or i >= n for i in selected):
            return False
        chosen = set(selected)
        edges = [(i, j) for i in range(n) for j in range(i + 1, n)
                 if adjacency[i, j] == 1 or adjacency[j, i] == 1]
        if any(i not in chosen and j not in chosen for i, j in edges):
            return False
        model = cp_model.CpModel()
        variables = [model.NewBoolVar(f"x_{i}") for i in range(n)]
        for i, j in edges:
            model.AddBoolOr([variables[i], variables[j]])
        model.Minimize(sum(variables))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 42
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return bool(len(selected) == int(round(solver.ObjectiveValue())))
    except Exception:
        return False

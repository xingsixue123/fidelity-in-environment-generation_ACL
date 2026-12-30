import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        n = len(adjacency)
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        selected = list(solution)
        if any(isinstance(node, (bool, np.bool_)) or not isinstance(node, (int, np.integer)) for node in selected):
            return False
        selected = [int(node) for node in selected]
        if len(set(selected)) != len(selected) or any(node < 0 or node >= n for node in selected):
            return False
        chosen = np.zeros(n, dtype=bool)
        chosen[selected] = True
        edges = [
            (i, j)
            for i in range(n)
            for j in range(i + 1, n)
            if adjacency[i, j] != 0 or adjacency[j, i] != 0
        ]
        if any(not chosen[i] and not chosen[j] for i, j in edges):
            return False
        model = cp_model.CpModel()
        variables = [model.NewBoolVar("") for _ in range(n)]
        for i, j in edges:
            model.AddBoolOr([variables[i], variables[j]])
        model.Minimize(sum(variables))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return len(selected) <= int(round(solver.ObjectiveValue()))
    except Exception:
        return False

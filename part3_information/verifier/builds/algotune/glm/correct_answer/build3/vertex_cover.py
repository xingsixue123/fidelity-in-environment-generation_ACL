import numbers

import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        selected = solution
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.isfinite(matrix).all():
            return False
        n = len(matrix)
        if not isinstance(selected, (list, tuple)):
            return False
        if any(not isinstance(node, numbers.Integral) for node in selected):
            return False
        selected = [int(node) for node in selected]
        if len(selected) != len(set(selected)) or any(node < 0 or node >= n for node in selected):
            return False
        covered = set(selected)
        edges = []
        for i in range(n):
            for j in range(i + 1, n):
                if matrix[i, j] != 0 or matrix[j, i] != 0:
                    edges.append((i, j))
                    if i not in covered and j not in covered:
                        return False
        model = cp_model.CpModel()
        variables = [model.NewBoolVar("") for _ in range(n)]
        for i, j in edges:
            model.AddBoolOr([variables[i], variables[j]])
        model.Minimize(sum(variables))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 0
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return len(selected) == int(solver.ObjectiveValue())
    except Exception:
        return False

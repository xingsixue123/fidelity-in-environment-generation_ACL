import numpy as np
from ortools.sat.python import cp_model


def _minimum_size(problem):
    n = len(problem)
    model = cp_model.CpModel()
    independent = [model.NewBoolVar(f"independent_{i}") for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if problem[i][j]:
                model.Add(independent[i] + independent[j] <= 1)
    model.Maximize(sum(independent))
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    return n - int(solver.ObjectiveValue()) if status == cp_model.OPTIMAL else None


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        if any(not isinstance(node, (int, np.integer)) for node in solution):
            return False
        selected = [int(node) for node in solution]
        if len(selected) != len(set(selected)) or any(node < 0 or node >= n for node in selected):
            return False
        covered = set(selected)
        for i in range(n):
            for j in range(i + 1, n):
                if problem[i][j] and i not in covered and j not in covered:
                    return False
        reference = _minimum_size(problem)
        return reference is not None and len(selected) <= reference
    except Exception:
        return False

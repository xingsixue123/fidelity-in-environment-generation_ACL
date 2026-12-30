import numbers
from itertools import permutations

import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        n = len(matrix)
        if matrix.shape != (n, n) or n < 2:
            return False
        if isinstance(solution, np.ndarray):
            solution = solution.tolist()
        if not isinstance(solution, list) or len(solution) != n + 1:
            return False
        if not all(isinstance(value, (int, np.integer)) and not isinstance(value, bool) for value in solution):
            return False
        if solution[0] != 0 or solution[-1] != 0 or len(set(solution[:-1])) != n or set(solution[:-1]) != set(range(n)):
            return False
        cost = 0.0
        for u, v in zip(solution[:-1], solution[1:]):
            distance = float(matrix[u, v])
            if distance <= 0 or not np.isfinite(distance):
                return False
            cost += distance
        best = float("inf")
        if n <= 10:
            for tour in permutations(range(1, n)):
                route = (0,) + tour + (0,)
                best = min(best, sum(matrix[u, v] for u, v in zip(route[:-1], route[1:])))
        else:
            from ortools.sat.python import cp_model
            model = cp_model.CpModel()
            variables = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
            model.AddCircuit([(u, v, variable) for (u, v), variable in variables.items()])
            model.Minimize(sum(matrix[i][j] * variables[i, j] for i in range(n) for j in range(n) if i != j))
            solver = cp_model.CpSolver()
            status = solver.Solve(model)
            if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                return False
            best = solver.ObjectiveValue()
        return cost <= best + 1e-6
    except Exception:
        return False

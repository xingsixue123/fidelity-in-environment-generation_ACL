import numbers

import numpy as np
from ortools.sat.python import cp_model


def _optimal_cost(matrix):
    n = len(matrix)
    if n <= 1:
        return 0
    if not np.all(np.isfinite(matrix)):
        return None
    if not np.all(matrix == np.floor(matrix)):
        return None
    model = cp_model.CpModel()
    variables = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, variable) for (i, j), variable in variables.items()])
    model.Minimize(sum(int(matrix[i, j]) * variable for (i, j), variable in variables.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 0
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return solver.ObjectiveValue()


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        tour = solution
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = len(matrix)
        if n < 2 or not np.isfinite(matrix).all():
            return False
        if not isinstance(tour, (list, tuple)) or len(tour) != n + 1:
            return False
        if any(not isinstance(city, numbers.Integral) for city in tour):
            return False
        cities = [int(city) for city in tour]
        if cities[0] != 0 or cities[-1] != 0 or len(set(cities[:-1])) != n:
            return False
        if any(city < 0 or city >= n for city in cities):
            return False
        cost = sum(matrix[cities[i], cities[i + 1]] for i in range(n))
        optimum = _optimal_cost(matrix)
        if optimum is None:
            return False
        return cost <= optimum + 1e-6 * (1.0 + abs(optimum))
    except Exception:
        return False

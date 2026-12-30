import numpy as np
from ortools.sat.python import cp_model


def _optimal_distance(problem):
    n = len(problem)
    model = cp_model.CpModel()
    arcs = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                arcs[i, j] = model.NewBoolVar(f"x_{i}_{j}")
    model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
    model.Minimize(sum(int(problem[i][j]) * variable for (i, j), variable in arcs.items()))
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    return int(solver.ObjectiveValue()) if status == cp_model.OPTIMAL else None


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        if len(solution) != n + 1 or solution[0] != 0 or solution[-1] != 0:
            return False
        cities = [int(city) for city in solution[1:-1]]
        if len(cities) != n - 1 or len(set(cities)) != n - 1 or any(city < 0 or city >= n for city in cities):
            return False
        tour = [0] + cities + [0]
        distance = sum(int(problem[tour[i]][tour[i + 1]]) for i in range(n))
        reference = _optimal_distance(problem)
        return reference is not None and distance <= reference
    except Exception:
        return False

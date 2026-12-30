import numpy as np
from ortools.sat.python import cp_model


def _optimum(problem):
    n = len(problem)
    model = cp_model.CpModel()
    arcs = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
    model.Minimize(sum(problem[i][j] * arcs[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue())


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not list:
            return False
        n = len(problem)
        if n < 2 or len(solution) != n + 1 or solution[0] != 0 or solution[-1] != 0:
            return False
        if any(isinstance(city, (bool, np.bool_)) or not isinstance(city, (int, np.integer)) for city in solution):
            return False
        if sorted(solution[1:-1]) != list(range(1, n)):
            return False
        cost = 0.0
        for start, end in zip(solution, solution[1:]):
            distance = problem[start][end]
            if distance <= 0:
                return False
            cost += distance
        optimum = _optimum(problem)
        return optimum is not None and cost <= optimum
    except Exception:
        return False

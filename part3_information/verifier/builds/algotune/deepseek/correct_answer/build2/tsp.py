import numpy as np
from ortools.sat.python import cp_model


def _tour_cost(distance, tour):
    return float(sum(distance[tour[i]][tour[i + 1]] for i in range(len(tour) - 1)))


def _optimal_cost(distance):
    n = len(distance)
    if n <= 1:
        return 0.0
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, var) for (i, j), var in x.items()])
    model.Minimize(sum(int(distance[i][j]) * var for (i, j), var in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return float(solver.ObjectiveValue())


def is_solution(problem, solution) -> bool:
    try:
        distance = np.asarray(problem, dtype=float)
        if distance.ndim != 2 or distance.shape[0] != distance.shape[1]:
            return False
        n = distance.shape[0]
        if not np.all(np.isfinite(distance)):
            return False

        tour_raw = list(solution)
        if len(tour_raw) != n + 1:
            return False
        tour = []
        for city in tour_raw:
            integer = int(city)
            if city != integer:
                return False
            tour.append(integer)
        if tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)) or len(set(tour[:-1])) != n:
            return False

        cost = _tour_cost(distance, tour)
        optimum = _optimal_cost(distance)
        if optimum is None:
            return False
        if abs(cost - optimum) > 1e-6 * max(1.0, abs(optimum)):
            return False
        return True
    except Exception:
        return False

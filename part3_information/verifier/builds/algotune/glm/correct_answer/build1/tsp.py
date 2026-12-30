import numpy as np
from ortools.sat.python import cp_model


def _tour_cost(tour, distances):
    return float(sum(distances[tour[i]][tour[i + 1]] for i in range(len(tour) - 1)))


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        if distances.ndim != 2 or distances.shape[0] != distances.shape[1] or not np.all(np.isfinite(distances)):
            return False
        n = len(distances)
        if n < 2 or np.any(distances < 0) or np.any(np.diag(distances) != 0):
            return False
        if not isinstance(solution, (list, tuple)) or len(solution) != n + 1:
            return False
        if solution[0] != 0 or solution[-1] != 0:
            return False
        if any(isinstance(city, (bool, np.bool_)) or int(city) != city for city in solution[1:-1]):
            return False
        if sorted(map(int, solution[1:-1])) != list(range(1, n)):
            return False
        tour = [int(city) for city in solution]
        cost = _tour_cost(tour, distances)

        model = cp_model.CpModel()
        edges = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, variable) for (i, j), variable in edges.items()])
        model.Minimize(sum(int(distances[i][j]) * variable for (i, j), variable in edges.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        optimum = float(solver.ObjectiveValue())
        return cost <= optimum + 1e-7 * max(1.0, abs(optimum))
    except Exception:
        return False

import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        if distances.ndim != 2 or distances.shape[0] != distances.shape[1]:
            return False
        n = len(distances)
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != n + 1:
            return False
        tour = list(solution)
        if any(isinstance(city, (bool, np.bool_)) or not isinstance(city, (int, np.integer)) for city in tour):
            return False
        tour = [int(city) for city in tour]
        if tour[0] != 0 or tour[-1] != 0 or sorted(tour[:-1]) != list(range(n)):
            return False
        candidate_cost = sum(float(distances[tour[i], tour[i + 1]]) for i in range(n))
        model = cp_model.CpModel()
        arcs = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
        model.Minimize(sum(int(problem[i][j]) * variable for (i, j), variable in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        optimum = float(solver.ObjectiveValue())
        return candidate_cost <= optimum + 1e-7 * max(1.0, abs(optimum))
    except Exception:
        return False

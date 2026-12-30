import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        n = distances.shape[0]
        if distances.shape != (n, n) or not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != n + 1:
            return False
        tour = list(solution)
        if any(isinstance(city, (bool, np.bool_)) or int(city) != float(city) for city in tour):
            return False
        tour = [int(city) for city in tour]
        if tour[0] != 0 or tour[-1] != 0 or sorted(tour[:-1]) != list(range(n)):
            return False
        candidate_cost = sum(float(distances[tour[i], tour[i + 1]]) for i in range(n))
        model = cp_model.CpModel()
        arcs = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
        model.Minimize(sum(distances[i, j] * arcs[i, j] for i in range(n) for j in range(n) if i != j))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return False
        return bool(candidate_cost <= solver.ObjectiveValue() + 1e-7 * max(1.0, abs(solver.ObjectiveValue())))
    except Exception:
        return False

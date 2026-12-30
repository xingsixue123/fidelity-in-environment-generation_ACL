import numpy as np
from ortools.sat.python import cp_model


def _reference_cost(distances):
    n = len(distances)
    if n <= 1:
        return 0.0
    model = cp_model.CpModel()
    arcs = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
    model.Minimize(sum(distances[i][j] * arcs[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError("TSP reference failed")
    return float(solver.ObjectiveValue())


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        n = len(distances)
        if type(solution) is not list or len(solution) != n + 1:
            return False
        if any(isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) for value in solution):
            return False
        tour = [int(value) for value in solution]
        if tour[0] != 0 or tour[-1] != 0 or sorted(tour[1:-1]) != list(range(1, n)):
            return False
        cost = 0.0
        for start, end in zip(tour, tour[1:]):
            distance = float(distances[start, end])
            if not np.isfinite(distance) or distance <= 0.0:
                return False
            cost += distance
        reference = _reference_cost(problem)
        return bool(cost <= reference)
    except Exception:
        return False

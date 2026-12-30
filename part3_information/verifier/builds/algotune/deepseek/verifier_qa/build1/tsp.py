import numpy as np
from ortools.sat.python import cp_model


def _tour_city(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    return None


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        if distances.ndim != 2 or distances.shape[0] != distances.shape[1] or distances.shape[0] < 2:
            return False
        n = distances.shape[0]
        if not np.all(np.isfinite(distances)):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        raw = list(solution)
        if len(raw) != n + 1:
            return False
        tour = []
        for value in raw:
            city = _tour_city(value)
            if city is None:
                return False
            tour.append(city)
        if tour[0] != 0 or tour[-1] != 0:
            return False
        if sorted(tour[1:-1]) != list(range(1, n)):
            return False
        for a, b in zip(tour[:-1], tour[1:]):
            if a == b or distances[a, b] <= 0:
                return False
        cost = float(sum(distances[tour[i], tour[i + 1]] for i in range(n)))

        model = cp_model.CpModel()
        x = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, var) for (i, j), var in x.items()])
        model.Minimize(sum(distances[i, j] * x[i, j] for i in range(n) for j in range(n) if i != j))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        optimum = float(solver.ObjectiveValue())
        if not np.isfinite(optimum):
            return False
        return bool(cost <= optimum + 1e-7)
    except Exception:
        return False

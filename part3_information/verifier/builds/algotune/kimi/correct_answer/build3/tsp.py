import numbers
import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        raw_tour = np.asarray(solution, dtype=object)
        if distances.ndim != 2 or distances.shape[0] != distances.shape[1] or raw_tour.shape != (len(distances) + 1,):
            return False
        if not np.all(np.isfinite(distances)):
            return False
        tour = []
        for value in raw_tour:
            if not isinstance(value, numbers.Integral) or isinstance(value, (bool, np.bool_)):
                return False
            tour.append(int(value))
        n = len(distances)
        if tour[0] != tour[-1] or sorted(tour[:-1]) != list(range(n)):
            return False
        candidate_cost = float(sum(distances[first, second] for first, second in zip(tour, tour[1:])))
        model = cp_model.CpModel()
        arcs = {(first, second): model.NewBoolVar(f"arc_{first}_{second}") for first in range(n) for second in range(n) if first != second}
        model.AddCircuit([(first, second, variable) for (first, second), variable in arcs.items()])
        model.Minimize(sum(int(problem[first][second]) * variable for (first, second), variable in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        optimum = float(solver.ObjectiveValue())
        return bool(abs(candidate_cost - optimum) <= 1e-8 * max(1.0, abs(optimum)))
    except Exception:
        return False

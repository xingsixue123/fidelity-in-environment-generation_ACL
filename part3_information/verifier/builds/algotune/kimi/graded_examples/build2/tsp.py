import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        if distances.ndim != 2 or distances.shape[0] != distances.shape[1] or not np.all(np.isfinite(distances)):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        size = len(distances)
        if len(solution) != size + 1:
            return False
        tour = []
        for value in solution:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                return False
            tour.append(int(value))
        if size < 1 or tour[0] != 0 or tour[-1] != 0 or sorted(tour[:-1]) != list(range(size)):
            return False
        cost = float(sum(distances[tour[index], tour[index + 1]] for index in range(size)))
        if size == 1:
            return bool(np.isclose(cost, distances[0, 0]))
        model = cp_model.CpModel()
        arcs = {}
        variables = []
        for first in range(size):
            for second in range(size):
                if first != second:
                    variable = model.NewBoolVar(f"arc_{first}_{second}")
                    arcs[first, second] = variable
                    variables.append((first, second, variable))
        model.AddCircuit(variables)
        model.Minimize(sum(distances[first, second] * variable for (first, second), variable in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        solver.parameters.num_workers = 1
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return False
        return bool(cost <= float(solver.ObjectiveValue()) + 1e-7 * max(1.0, abs(float(solver.ObjectiveValue()))))
    except BaseException:
        return False

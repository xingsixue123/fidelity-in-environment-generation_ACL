import numbers
import numpy as np
from ortools.sat.python import cp_model


def _optimal_cost(distances):
    n = len(distances)
    model = cp_model.CpModel()
    arcs = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
    model.Minimize(sum(float(distances[i][j]) * variable for (i, j), variable in arcs.items()))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.num_workers = 1
    if np.issubdtype(np.asarray(distances).dtype, np.integer):
        model.ClearObjective()
        model.Minimize(sum(int(distances[i][j]) * variable for (i, j), variable in arcs.items()))
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError("No tour")
    return float(solver.ObjectiveValue())


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        n = distances.shape[0]
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != n + 1:
            return False
        if any(isinstance(node, (bool, np.bool_)) or not isinstance(node, numbers.Integral) for node in solution):
            return False
        tour = [int(node) for node in solution]
        if tour[0] != 0 or tour[-1] != 0 or sorted(tour[:-1]) != list(range(n)):
            return False
        candidate_cost = float(sum(distances[tour[i], tour[i + 1]] for i in range(n)))
        return bool(np.isclose(candidate_cost, _optimal_cost(problem), rtol=1e-8, atol=1e-8))
    except Exception:
        return False

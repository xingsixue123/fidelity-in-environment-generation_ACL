import numpy as np
from ortools.sat.python import cp_model


def _reference_cost(distances):
    n = len(distances)
    if n <= 1:
        return 0.0
    integer_distances = np.rint(np.asarray(distances, dtype=float)).astype(int)
    if not np.array_equal(integer_distances, distances):
        raise ValueError('CP-SAT requires integer distances')
    model = cp_model.CpModel()
    arcs = {(i, j): model.NewBoolVar(f'x[{i},{j}]') for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
    model.Minimize(sum(int(integer_distances[i][j]) * arcs[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError('TSP reference failed')
    value = float(solver.ObjectiveValue())
    if not np.isfinite(value):
        raise RuntimeError('TSP reference failed')
    return value


def _check(problem, solution):
    distances = np.asarray(problem, dtype=float)
    if distances.ndim != 2 or distances.shape[0] != distances.shape[1] or not np.all(np.isfinite(distances)):
        return False
    n = len(distances)
    if not isinstance(solution, (list, tuple, np.ndarray)):
        return False
    raw = np.asarray(solution, dtype=object)
    if raw.ndim != 1 or len(raw) != n + 1:
        return False
    tour = []
    for value in raw:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
            return False
        tour.append(int(value))
    if tour[0] != 0 or tour[-1] != 0 or sorted(tour[1:-1]) != list(range(1, n)):
        return False
    cost = 0.0
    for u, v in zip(tour[:-1], tour[1:]):
        if distances[u, v] <= 0:
            return False
        cost += float(distances[u, v])
    reference = _reference_cost(problem)
    return bool(cost <= reference + 1e-9)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False

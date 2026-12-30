import numpy as np
from ortools.sat.python import cp_model


def _reference_tour(problem):
    n = len(problem)
    if n <= 1:
        return [0, 0]
    model = cp_model.CpModel()
    x = {
        (i, j): model.NewBoolVar(f'x[{i},{j}]')
        for i in range(n)
        for j in range(n)
        if i != j
    }
    model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
    model.Minimize(sum(problem[i][j] * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    path = []
    current = 0
    while len(path) < n:
        path.append(current)
        nxt = None
        for candidate in range(n):
            if current != candidate and solver.Value(x[current, candidate]) == 1:
                nxt = candidate
                break
        if nxt is None:
            return None
        current = nxt
    path.append(0)
    return path


def _tour_cost(problem, tour):
    total = 0
    for a, b in zip(tour[:-1], tour[1:]):
        total += problem[a][b]
    return total


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        if n == 0:
            return False
        for row in problem:
            if len(row) != n:
                return False

        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != n + 1:
            return False
        tour = []
        for value in solution:
            if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
                return False
            tour.append(int(value))
        if tour[0] != 0 or tour[-1] != 0:
            return False
        middle = tour[1:-1]
        if sorted(middle) != list(range(1, n)):
            return False

        for a, b in zip(tour[:-1], tour[1:]):
            if not (problem[a][b] > 0):
                return False

        ref_tour = _reference_tour(problem)
        if ref_tour is None or len(ref_tour) != n + 1:
            return False
        optimum = _tour_cost(problem, ref_tour)
        if _tour_cost(problem, tour) > optimum + 1e-6:
            return False
        return True
    except Exception:
        return False

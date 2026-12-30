import math
from ortools.sat.python import cp_model


_cache = {}


def _optimum(distance):
    key = tuple(tuple(row) for row in distance)
    if key in _cache:
        return _cache[key]
    n = len(distance)
    if n <= 1:
        return 0
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, var) for (i, j), var in x.items()])
    model.Minimize(sum(int(distance[i][j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
    value = float(solver.ObjectiveValue()) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else float("inf")
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = value
    return value


def is_solution(problem, solution) -> bool:
    try:
        distance = [[int(v) for v in row] for row in problem]
        n = len(distance)
        if n == 0 or any(len(row) != n for row in distance):
            return False
        tour = [int(v) for v in list(solution)]
        if n == 1:
            return tour in ([0, 0], [0])
        if len(tour) != n + 1 or tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False
        cost = sum(distance[tour[i]][tour[i + 1]] for i in range(n))
        optimum = _optimum(distance)
        return bool(math.isfinite(optimum) and cost <= optimum + 1e-6)
    except Exception:
        return False

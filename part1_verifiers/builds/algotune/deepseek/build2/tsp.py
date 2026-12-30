import numpy as np
from ortools.sat.python import cp_model


def _cp_sat_optimum(distance):
    n = len(distance)
    if n == 1:
        return 0.0
    model = cp_model.CpModel()
    edges = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(i, j, var) for (i, j), var in edges.items()])
    scale = 1_000_000
    model.Minimize(sum(int(round(distance[i, j] * scale)) * edges[i, j]
                       for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue()) / scale


def is_solution(problem, solution) -> bool:
    try:
        distance = np.asarray(problem, dtype=float)
        if distance.ndim != 2 or distance.shape[0] != distance.shape[1] or not np.all(np.isfinite(distance)):
            return False
        n = len(distance)
        tour = np.asarray(solution)
        if tour.ndim != 1 or len(tour) != n + 1 or tour.dtype.kind not in "iuf":
            return False
        floats = tour.astype(float)
        if not np.all(np.isfinite(floats)):
            return False
        tour_int = np.rint(floats).astype(np.int64)
        if not np.allclose(floats, tour_int, rtol=0.0, atol=1e-8):
            return False
        if tour_int[0] != tour_int[-1]:
            return False
        if sorted(tour_int[:-1].tolist()) != list(range(n)):
            return False

        value = 0.0
        for i in range(n):
            value += distance[tour_int[i], tour_int[i + 1]]
        optimum = _cp_sat_optimum(distance)
        if optimum is None:
            return False
        return abs(float(value) - optimum) <= 1e-6 * max(1.0, abs(optimum))
    except Exception:
        return False

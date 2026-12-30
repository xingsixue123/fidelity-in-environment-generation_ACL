import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        n = matrix.shape[0]
        tour_values = np.asarray(solution)
        if tour_values.ndim != 1 or len(tour_values) != n + 1:
            return False
        rounded_tour = np.rint(tour_values)
        if np.any(np.abs(tour_values - rounded_tour) > 1e-9):
            return False
        tour = rounded_tour.astype(int).tolist()
        if tour[0] != 0 or tour[-1] != 0:
            return False
        if any(city < 0 or city >= n for city in tour):
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False
        tour_cost = float(sum(matrix[tour[i], tour[i + 1]] for i in range(n)))
        from ortools.sat.python import cp_model
        model = cp_model.CpModel()
        arcs = {(u, v): model.NewBoolVar(f"x_{u}_{v}") for u in range(n) for v in range(n) if u != v}
        model.AddCircuit([(u, v, variable) for (u, v), variable in arcs.items()])
        model.Minimize(sum(int(matrix[u, v]) * variable for (u, v), variable in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return False
        optimal_cost = solver.ObjectiveValue()
        return tour_cost <= optimal_cost + 1e-6 * max(1.0, abs(optimal_cost))
    except Exception:
        return False

from ortools.sat.python import cp_model


def is_solution(problem, solution):
    try:
        n = len(problem)
        if not isinstance(solution, (list, tuple)) or len(solution) != n + 1:
            return False
        if solution[0] != 0 or solution[-1] != 0:
            return False
        if any(isinstance(v, bool) or not isinstance(v, int) for v in solution):
            return False
        if sorted(solution[1:-1]) != list(range(1, n)):
            return False
        tour_cost = 0
        for u, v in zip(solution[:-1], solution[1:]):
            distance = problem[u][v]
            if distance <= 0:
                return False
            tour_cost += distance
        model = cp_model.CpModel()
        variables = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(u, v, var) for (u, v), var in variables.items()])
        model.Minimize(sum(problem[i][j] * var for (i, j), var in variables.items()))
        solver = cp_model.CpSolver()
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return tour_cost <= solver.ObjectiveValue() + 1e-6
    except Exception:
        return False

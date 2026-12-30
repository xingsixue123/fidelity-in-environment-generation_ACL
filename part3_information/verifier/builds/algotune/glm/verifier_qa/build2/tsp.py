import contextlib
import io

from ortools.sat.python import cp_model


def is_solution(problem, solution):
    try:
        n = len(problem)
        if not isinstance(solution, list) or len(solution) != n + 1 or solution[0] != 0 or solution[-1] != 0:
            return False
        if set(solution[1:-1]) != set(range(1, n)):
            return False
        for value in solution:
            if isinstance(value, bool) or not isinstance(value, int):
                return False
        cost = sum(problem[solution[i]][solution[i + 1]] for i in range(n))
        if any(problem[solution[i]][solution[i + 1]] <= 0 for i in range(n)):
            return False
        model = cp_model.CpModel()
        variables = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(u, v, variable) for (u, v), variable in variables.items()])
        model.Minimize(sum(problem[i][j] * variables[i, j] for (i, j) in variables))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        with contextlib.redirect_stdout(io.StringIO()):
            status = solver.Solve(model)
        return status == cp_model.OPTIMAL and cost <= solver.ObjectiveValue() + 1e-6
    except Exception:
        return False

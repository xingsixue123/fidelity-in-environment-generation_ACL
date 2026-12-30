import numbers

from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = [[int(value) for value in row] for row in problem]
        size = len(distances)
        if size < 2 or any(len(row) != size for row in distances):
            return False
        if not isinstance(solution, (list, tuple)) or len(solution) != size + 1:
            return False
        if any(isinstance(city, bool) or not isinstance(city, numbers.Integral) for city in solution):
            return False
        if solution[0] != 0 or solution[-1] != 0 or sorted(solution[:-1]) != list(range(size)):
            return False
        submitted_cost = sum(distances[solution[index]][solution[index + 1]] for index in range(size))
        model = cp_model.CpModel()
        arcs = {(row, column): model.NewBoolVar(f"x_{row}_{column}") for row in range(size) for column in range(size) if row != column}
        model.AddCircuit([(row, column, variable) for (row, column), variable in arcs.items()])
        model.Minimize(sum(distances[row][column] * variable for (row, column), variable in arcs.items()))
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = False
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return submitted_cost == int(round(solver.ObjectiveValue()))
    except Exception:
        return False

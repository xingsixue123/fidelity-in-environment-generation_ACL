import numpy as np

from ortools.sat.python import cp_model

from _validator_utils import integer_vector


def is_solution(problem, solution) -> bool:
    try:
        matrix = problem
        n = len(matrix)
        selected = integer_vector(solution, None)
        if selected is None or np.any(selected < 0) or np.any(selected >= n) or np.unique(selected).size != selected.size:
            return False
        selected_set = {int(vertex) for vertex in selected}
        for i in range(n):
            for j in range(i + 1, n):
                if int(matrix[i][j]) == 1 and i not in selected_set and j not in selected_set:
                    return False
        model = cp_model.CpModel()
        variables = [model.NewBoolVar(f"v_{i}") for i in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                if int(matrix[i][j]) == 1:
                    model.Add(variables[i] + variables[j] >= 1)
        model.Minimize(sum(variables))
        solver = cp_model.CpSolver()
        status = solver.Solve(model)
        return status == cp_model.OPTIMAL and len(selected_set) == solver.ObjectiveValue()
    except Exception:
        return False

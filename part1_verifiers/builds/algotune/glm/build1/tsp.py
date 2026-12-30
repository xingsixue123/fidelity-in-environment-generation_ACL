import numpy as np
from ortools.sat.python import cp_model

from _validator_utils import integer_vector


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        n = matrix.shape[0]
        tour = integer_vector(solution, n + 1)
        if tour is None or tour[0] != 0 or tour[-1] != 0:
            return False
        if np.unique(tour[:-1]).size != n or np.any(tour[:-1] < 0) or np.any(tour[:-1] >= n):
            return False
        cost = sum(float(matrix[int(tour[i]), int(tour[i + 1])]) for i in range(n))
        model = cp_model.CpModel()
        arcs = {(i, j): model.NewBoolVar(f"x_{i}_{j}") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
        model.Minimize(sum(int(round(matrix[i][j])) * variable for (i, j), variable in arcs.items()))
        solver = cp_model.CpSolver()
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            return False
        return cost <= solver.ObjectiveValue() + 1e-6
    except Exception:
        return False


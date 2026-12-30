import numbers
import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        raw_cover = np.asarray(solution, dtype=object)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1] or raw_cover.ndim != 1:
            return False
        n = len(adjacency)
        cover = []
        for value in raw_cover:
            if not isinstance(value, numbers.Integral) or isinstance(value, (bool, np.bool_)):
                return False
            vertex = int(value)
            if vertex < 0 or vertex >= n:
                return False
            cover.append(vertex)
        if len(set(cover)) != len(cover):
            return False
        selected = set(cover)
        edges = [(first, second) for first in range(n) for second in range(first + 1, n) if adjacency[first, second] != 0 or adjacency[second, first] != 0]
        if any(first not in selected and second not in selected for first, second in edges):
            return False
        model = cp_model.CpModel()
        variables = [model.NewBoolVar(f"vertex_{vertex}") for vertex in range(n)]
        for first, second in edges:
            model.AddBoolOr([variables[first], variables[second]])
        model.Minimize(sum(variables))
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        return bool(status == cp_model.OPTIMAL and len(cover) == int(round(solver.ObjectiveValue())))
    except Exception:
        return False

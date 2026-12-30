import numpy as np
from ortools.sat.python import cp_model


def _optimal_size(adjacency):
    n = len(adjacency)
    edges = []
    loops = []
    for i in range(n):
        if adjacency[i][i]:
            loops.append(i)
        for j in range(i + 1, n):
            if adjacency[i][j] or adjacency[j][i]:
                edges.append((i, j))
    if not edges and not loops:
        return 0

    model = cp_model.CpModel()
    selected = [model.NewBoolVar(f"x{i}") for i in range(n)]
    for i, j in edges:
        model.AddBoolOr([selected[i], selected[j]])
    for i in loops:
        model.Add(selected[i] == 1)
    model.Minimize(sum(selected))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem, dtype=float)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        n = adjacency.shape[0]

        selected = list(solution)
        chosen = []
        for vertex in selected:
            integer = int(vertex)
            if vertex != integer:
                return False
            chosen.append(integer)
        if len(set(chosen)) != len(chosen):
            return False
        if any(v < 0 or v >= n for v in chosen):
            return False
        cover = set(chosen)

        for i in range(n):
            if adjacency[i][i] and i not in cover:
                return False
            for j in range(i + 1, n):
                if adjacency[i][j] or adjacency[j][i]:
                    if i not in cover and j not in cover:
                        return False

        optimum = _optimal_size(adjacency)
        if optimum is None or len(chosen) != optimum:
            return False
        return True
    except Exception:
        return False

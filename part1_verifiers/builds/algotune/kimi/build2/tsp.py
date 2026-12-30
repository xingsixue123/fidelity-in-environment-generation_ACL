import numpy as np
from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        distances = np.asarray(problem, dtype=float)
        if distances.ndim != 2 or distances.shape[0] != distances.shape[1]:
            return False
        n = len(distances)
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != n + 1:
            return False
        tour = []
        for city in solution:
            if isinstance(city, (bool, np.bool_)):
                return False
            index = int(city)
            if float(city) != index or not 0 <= index < n:
                return False
            tour.append(index)
        if tour[0] != 0 or tour[-1] != 0 or sorted(tour[:-1]) != list(range(n)):
            return False
        candidate_cost = sum(distances[tour[i], tour[i + 1]] for i in range(n))
        model = cp_model.CpModel()
        arcs = {
            (i, j): model.NewBoolVar(f"x_{i}_{j}")
            for i in range(n)
            for j in range(n)
            if i != j
        }
        model.AddCircuit([(i, j, variable) for (i, j), variable in arcs.items()])
        model.Minimize(sum(int(distances[i, j]) * arcs[i, j] for i, j in arcs))
        solver = cp_model.CpSolver()
        if solver.Solve(model) != cp_model.OPTIMAL:
            return False
        return candidate_cost <= solver.ObjectiveValue() + 1e-7
    except BaseException:
        return False

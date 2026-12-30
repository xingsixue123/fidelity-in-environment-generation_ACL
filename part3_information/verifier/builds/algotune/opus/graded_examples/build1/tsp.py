"""Validator for tsp.

The answer is a closed tour [c0, c1, ..., c_{n-1}, c0] (list/tuple/1-D array of integer city
indices; integral floats tolerated): length n + 1, first == last, every city exactly once among the
first n entries. Any starting city is accepted; the direction is the one given (the distance matrix
is asymmetric). Accept iff its length sum D[c_i][c_{i+1}] is <= the optimal tour length, computed
with the reference CP-SAT circuit model (time limit 120 s; if optimality is not proven in time the
best tour found is the bar).
"""
import math

import numpy as np


def _optimal_length(D):
    from ortools.sat.python import cp_model

    n = len(D)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(D[i][j] * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 120.0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return float(solver.ObjectiveValue())


def _as_index(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        fv = float(v)
        if math.isfinite(fv) and fv == int(fv):
            return int(fv)
    return None


def is_solution(problem, solution) -> bool:
    try:
        D = [list(row) for row in problem]
        n = len(D)
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        if isinstance(solution, np.ndarray) and solution.ndim != 1:
            return False
        try:
            seq = list(solution)
        except Exception:
            return False
        tour = []
        for v in seq:
            iv = _as_index(v)
            if iv is None:
                return False
            tour.append(iv)
        if n <= 1:
            return tour == [0, 0] or (n == 1 and tour == [0])
        if len(tour) != n + 1 or tour[0] != tour[-1]:
            return False
        if sorted(tour[:-1]) != list(range(n)):
            return False
        length = float(sum(D[tour[i]][tour[i + 1]] for i in range(n)))
        best = _optimal_length(D)
        if best is None:
            return False
        return bool(length <= best + 1e-9 * max(1.0, abs(best)))
    except Exception:
        return False

"""Validator for the minimum vertex cover task."""
import numpy as np
from ortools.sat.python import cp_model


def _minimum_cover_size(A):
    n = A.shape[0]
    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x[{i}]") for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if A[i][j] != 0:
                model.Add(x[i] + x[j] >= 1)
    model.Minimize(sum(x))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]

        vals = np.asarray(solution).reshape(-1)
        selected = []
        for v in vals:
            if isinstance(v, (bool, np.bool_)):
                return False
            fv = float(v)
            if not np.isfinite(fv) or abs(fv - round(fv)) > 1e-9:
                return False
            iv = int(round(fv))
            if iv < 0 or iv >= n:
                return False
            selected.append(iv)
        if len(set(selected)) != len(selected):
            return False
        S = set(selected)

        # Every edge must be covered.
        for i in range(n):
            for j in range(i + 1, n):
                if A[i][j] != 0 and i not in S and j not in S:
                    return False

        min_size = _minimum_cover_size(A)
        if min_size is None:
            return False
        return len(selected) == min_size
    except Exception:
        return False

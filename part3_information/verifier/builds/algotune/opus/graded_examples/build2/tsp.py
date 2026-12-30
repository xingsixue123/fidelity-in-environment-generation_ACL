"""Validator for tsp (asymmetric distances allowed).

Solution: a closed tour as a sequence of n+1 integer city indices (list / tuple / 1-D array) whose first and last
entries are equal and whose first n entries are a permutation of 0..n-1 (the reference starts at city 0; any start
city is accepted since it is the same tour).  Its length, following the given direction, must equal the optimal
tour length computed exactly with OR-Tools CP-SAT (AddCircuit model, as the reference; tolerance 1e-9 relative for
non-integer distances).  For n <= 1 the tour [0, 0] is expected.
"""
import math

import numpy as np


def _tour(sol, n):
    if sol is None or isinstance(sol, (str, bytes, dict, set)):
        return None
    a = np.asarray(sol)
    if a.dtype == object or a.ndim != 1:
        return None
    if a.dtype.kind in "iu":
        a = a.astype(np.int64)
    elif a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        a = a.astype(np.int64)
    else:
        return None
    return a


def _optimal_cost(D):
    from ortools.sat.python import cp_model
    n = D.shape[0]
    integral = np.all(D == np.round(D))
    scale = 1.0
    if not integral:
        scale = 1e6
    C = np.round(D * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {}
    arcs = []
    for i in range(n):
        for j in range(n):
            if i != j:
                v = model.NewBoolVar(f"x{i}_{j}")
                x[i, j] = v
                arcs.append((i, j, v))
    model.AddCircuit(arcs)
    model.Minimize(sum(int(C[i, j]) * x[i, j] for (i, j) in x))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    st = solver.Solve(model)
    if st != cp_model.OPTIMAL:
        return None, integral
    if integral:
        return float(solver.ObjectiveValue()), True
    tour_val = sum(float(D[i, j]) for (i, j) in x if solver.Value(x[i, j]))
    return tour_val, False


def _check(problem, solution):
    D = np.asarray(problem, dtype=float)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        return False
    n = D.shape[0]
    t = _tour(solution, n)
    if t is None:
        return False
    if n <= 1:
        return t.tolist() == [0, 0]
    if t.size != n + 1 or t[0] != t[-1]:
        return False
    if np.any(t < 0) or np.any(t >= n):
        return False
    if np.unique(t[:-1]).size != n:
        return False
    cost = float(np.sum(D[t[:-1], t[1:]]))
    if not math.isfinite(cost):
        return False
    opt, integral = _optimal_cost(D)
    if opt is None:
        return False
    if integral:
        return cost <= opt + 1e-9
    return cost <= opt * (1 + 1e-9) + 1e-9


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

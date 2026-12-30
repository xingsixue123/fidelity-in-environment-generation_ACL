"""Validator for the tsp task.

Accepted: a list (or 1-D array) of n+1 integer city indices that starts and ends at the same city and visits
every city exactly once in between (any start city; the given direction is the one that is costed), whose
total cost equals the optimal tour cost. Optimality is certified by an assignment-problem lower bound when it
is tight, and otherwise by solving the instance to proven optimality with OR-tools CP-SAT (AddCircuit, same
model as the reference, hinted with the candidate tour) and comparing costs. For n == 1 the tour [0, 0] is
accepted.
"""
import numpy as np
from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _int_list(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.dtype.kind == "O":
        try:
            a = a.astype(np.float64)
        except Exception:
            return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _check(problem, solution):
    D = np.asarray(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        return False
    n = D.shape[0]
    tour = _int_list(solution)
    if tour is None:
        return False
    if n <= 1:
        return tour.tolist() == [0, 0]
    if tour.shape[0] != n + 1 or tour[0] != tour[-1]:
        return False
    body = tour[:-1]
    if body.min() < 0 or body.max() >= n or np.unique(body).shape[0] != n:
        return False
    cost = float(np.sum(D[tour[:-1], tour[1:]]))

    integral = bool(np.all(D == np.round(D)))
    tol = 1e-9 * max(1.0, abs(cost))

    # assignment lower bound
    big = float(np.sum(np.abs(D))) + 1.0
    Dm = D.copy()
    np.fill_diagonal(Dm, big)
    r, c = linear_sum_assignment(Dm)
    lb = float(Dm[r, c].sum())
    if cost <= lb + tol:
        return True
    if n <= 3:
        # with n <= 3 there are at most 2 directed tours; compare directly
        alt = tour.copy()
        alt[1:-1] = alt[1:-1][::-1]
        return cost <= float(np.sum(D[alt[:-1], alt[1:]])) + tol
    return _no_better_tour(D, tour, cost, integral)


def _no_better_tour(D, tour, cost, integral):
    """Solve the TSP to optimality with CP-SAT (hinted with the candidate tour) and compare."""
    from ortools.sat.python import cp_model
    n = D.shape[0]
    if integral:
        W = D.astype(np.int64)
        slack = 0
        scaled_cost = int(round(cost))
    else:
        scale = 1e6 / max(1.0, float(np.max(np.abs(D))))
        W = np.round(D * scale).astype(np.int64)
        slack = n + 1  # rounding error of n arcs
        scaled_cost = int(np.sum(W[tour[:-1], tour[1:]]))
    nxt = {int(tour[i]): int(tour[i + 1]) for i in range(n)}
    model = cp_model.CpModel()
    x = {}
    arcs = []
    for i in range(n):
        for j in range(n):
            if i != j:
                v = model.NewBoolVar(f"x{i}_{j}")
                x[i, j] = v
                arcs.append((i, j, v))
                model.AddHint(v, 1 if nxt[i] == j else 0)
    model.AddCircuit(arcs)
    model.Minimize(sum(int(W[i, j]) * v for (i, j), v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    solver.parameters.max_time_in_seconds = 600.0
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return False
    best = int(round(solver.ObjectiveValue()))
    return scaled_cost <= best + slack

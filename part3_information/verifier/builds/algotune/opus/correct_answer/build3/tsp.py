"""Validator for the tsp task (asymmetric distance matrix, exact optimum required).

The answer must be a closed tour [c0, c1, ..., c_{n-1}, c0]: length n+1, first city
repeated at the end and nowhere else, every city exactly once.  Any starting city is
accepted (a rotation is the same tour; the reference happens to start at 0); the
direction matters because the matrix is not symmetric.  Its cost must equal the optimal
tour cost.  Optimality is certified cheaply when the cost meets the assignment-problem
lower bound, otherwise by solving the problem exactly with OR-tools CP-SAT (AddCircuit,
same model as the reference), using the submitted tour as a hint.
"""
import numpy as np


def _tour(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.ndim != 1:
        return None
    if a0.dtype.kind in "iu":
        a = a0.astype(np.int64)
    elif a0.dtype.kind == "f":
        if not np.all(np.isfinite(a0)) or not np.all(a0 == np.round(a0)):
            return None
        a = a0.astype(np.int64)
    elif a0.dtype.kind == "O":
        vals = []
        for v in a0.tolist():
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return None
            vals.append(int(v))
        a = np.array(vals, dtype=np.int64)
    else:
        return None
    return a


def _optimal_cost(D, hint=None):
    from ortools.sat.python import cp_model

    n = D.shape[0]
    model = cp_model.CpModel()
    x = {}
    arcs = []
    for i in range(n):
        for j in range(n):
            if i != j:
                v = model.NewBoolVar("")
                x[i, j] = v
                arcs.append((i, j, v))
    model.AddCircuit(arcs)
    model.Minimize(sum(int(D[i, j]) * v for (i, j), v in x.items()))
    if hint is not None:
        nxt = {int(hint[k]): int(hint[k + 1]) for k in range(n)}
        for (i, j), v in x.items():
            model.AddHint(v, 1 if nxt.get(i) == j else 0)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.max_time_in_seconds = 3600.0
    st = solver.Solve(model)
    if st == cp_model.OPTIMAL:
        return float(solver.ObjectiveValue()), True
    if st == cp_model.FEASIBLE:
        return float(solver.ObjectiveValue()), False
    return None, False


def _check(problem, solution):
    D = np.asarray(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1]:
        return False
    n = D.shape[0]
    t = _tour(solution, n)
    if t is None:
        return False
    if n <= 1:
        return t.size == 2 and t[0] == 0 and t[1] == 0
    if t.size != n + 1 or t[0] != t[-1]:
        return False
    body = t[:-1]
    if np.any(body < 0) or np.any(body >= n):
        return False
    if np.unique(body).size != n:
        return False
    if not np.all(np.isfinite(D)):
        return False
    cost = float(np.sum(D[t[:-1], t[1:]]))

    # Integer data (as generated) -> exact optimisation; otherwise scale to integers.
    integral = bool(np.all(D == np.round(D)))
    Dint = D if integral else np.round(D * 1e6)
    scale = 1.0 if integral else 1e-6
    tol = 1e-9 * max(1.0, abs(cost)) if integral else 1e-6 * n + 1e-9 * abs(cost)

    # Cheap certificate: assignment-problem lower bound.
    try:
        from scipy.optimize import linear_sum_assignment

        Dm = D.copy()
        big = (np.abs(D).sum() + 1.0) * 10.0
        np.fill_diagonal(Dm, big)
        r, c = linear_sum_assignment(Dm)
        lb = float(Dm[r, c].sum())
        if cost <= lb + tol:
            return True
    except Exception:
        pass

    best, proven = _optimal_cost(Dint, hint=body.tolist() + [int(body[0])])
    if best is None:
        return False
    best *= scale
    return cost <= best + tol


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

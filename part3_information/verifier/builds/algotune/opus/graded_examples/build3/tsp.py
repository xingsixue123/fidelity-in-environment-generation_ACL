"""Validator for tsp (asymmetric distance matrix, directed tour).

Accepted iff the answer is a sequence of n+1 integer city indices that starts and ends at the same city and visits
every city exactly once in between (any starting city / rotation allowed), and its length (summed along the listed
order) equals the optimal tour length computed with OR-tools CP-SAT (same model as the reference).
"""
import numpy as np


def _optimal_cost(D):
    from ortools.sat.python import cp_model
    n = len(D)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar(f"x[{i},{j}]") for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for (u, v), var in x.items()])
    model.Minimize(sum(int(D[i][j]) * x[i, j] for i in range(n) for j in range(n) if i != j))
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue())


def _check(problem, solution):
    D = problem
    n = len(D)
    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1 or solution.dtype.kind not in "iu":
            return False
        tour = [int(v) for v in solution.tolist()]
    elif not isinstance(solution, (list, tuple)):
        return False
    else:
        tour = []
        for v in solution:
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return False
            tour.append(int(v))
    if n <= 1:
        return tour == [0, 0]
    if len(tour) != n + 1 or tour[0] != tour[-1]:
        return False
    if sorted(tour[:-1]) != list(range(n)):
        return False
    Dm = np.asarray(D, dtype=np.float64)
    if Dm.shape != (n, n):
        return False
    cost = float(sum(Dm[tour[i], tour[i + 1]] for i in range(n)))
    if any(float(v) != int(v) for v in Dm.ravel()):
        return False  # generator only produces integer distances; the CP-SAT reference needs them
    opt = _optimal_cost(D)
    if opt is None:
        return False
    return cost <= opt + 1e-9 * max(1.0, abs(opt))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

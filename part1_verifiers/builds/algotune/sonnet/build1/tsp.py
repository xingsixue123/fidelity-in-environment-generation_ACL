"""Validator for tsp: a closed tour [c0, c1, ..., c_{n-1}, c0] visiting every city exactly once whose length equals
the optimal tour length (computed exactly with OR-tools CP-SAT AddCircuit, asymmetric distances allowed).
The tour may start at any city (it is a cycle); the first and last entries must be equal."""
import numpy as np


def _optimal_length(D):
    from ortools.sat.python import cp_model
    n = len(D)
    model = cp_model.CpModel()
    x = {(i, j): model.NewBoolVar('x_%d_%d' % (i, j)) for i in range(n) for j in range(n) if i != j}
    model.AddCircuit([(u, v, var) for ((u, v), var) in x.items()])
    model.Minimize(sum(int(D[i][j]) * x[i, j] for (i, j) in x))  # distances are integers
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 1
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return int(round(solver.ObjectiveValue()))


def is_solution(problem, solution):
    try:
        D = np.asarray(problem)
        n = D.shape[0]
        if D.ndim != 2 or D.shape[1] != n:
            return False
        if isinstance(solution, dict) or solution is None:
            return False
        tour = np.asarray(solution)
        if tour.ndim != 1 or tour.dtype.kind not in 'iu' or tour.shape[0] != n + 1:
            return False
        tour = tour.astype(np.int64)
        if tour[0] != tour[-1]:
            return False
        if tour.min() < 0 or tour.max() >= n:
            return False
        if len(set(tour[:-1].tolist())) != n:
            return False
        length = sum(D[tour[i], tour[i + 1]] for i in range(n))
        if n <= 2:
            return True
        if np.all(D == np.round(D)):
            opt = _optimal_length(D)
            if opt is None:
                return False
            return bool(length <= opt)
        # non-integer distances (not produced by the generator): solve on a 1e-6 grid
        Ds = np.round(D * 1e6).astype(np.int64)
        opt = _optimal_length(Ds)
        if opt is None:
            return False
        return bool(length * 1e6 <= opt + 1e-3 * n + 1e-9 * abs(opt))
    except Exception:
        return False

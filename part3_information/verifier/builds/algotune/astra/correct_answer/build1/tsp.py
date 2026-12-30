"""Standalone solution validator for tsp."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _indices(value, shape, upper):
    a = _real(value, shape)
    if np.any(a < 0) or np.any(a >= upper) or np.any(a != np.floor(a)):
        raise ValueError("invalid indices")
    return a.astype(np.int64)


from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        route = _indices(solution, (n+1,), n)
        if route[0] != route[-1] or len(np.unique(route[:-1])) != n:
            return False
        cost = sum(int(problem[int(a)][int(b)]) for a, b in zip(route[:-1], route[1:]))
        if n <= 1:
            return True
        model = cp_model.CpModel()
        arcs = {(i, j): model.NewBoolVar("") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i, j, x) for (i, j), x in arcs.items()])
        # Feasibility of a strictly cheaper tour is the only remaining question.
        model.Add(sum(int(problem[i][j])*x for (i, j), x in arcs.items()) <= cost-1)
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        return solver.Solve(model) == cp_model.INFEASIBLE
    except Exception:
        return False

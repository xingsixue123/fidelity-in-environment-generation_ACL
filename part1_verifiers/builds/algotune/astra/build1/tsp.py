"""Solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from ortools.sat.python import cp_model


def is_solution(problem, solution) -> bool:
    try:
        n = len(problem)
        route = _ints(solution, 0, n)
        if route.shape != (n+1,) or n == 0 or route[0] != route[-1]:
            return False
        if not np.array_equal(np.sort(route[:-1]), np.arange(n)):
            return False
        if n == 1:
            return True
        cost = sum(int(problem[int(a)][int(b)]) for a,b in zip(route[:-1],route[1:]))
        model = cp_model.CpModel()
        edges = {(i,j): model.NewBoolVar(f"e_{i}_{j}") for i in range(n) for j in range(n) if i != j}
        model.AddCircuit([(i,j,var) for (i,j),var in edges.items()])
        model.Add(sum(int(problem[i][j])*var for (i,j),var in edges.items()) <= cost-1)
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        # Costs are generated as integers, so infeasibility proves exact optimality.
        return bool(solver.Solve(model) == cp_model.INFEASIBLE)
    except Exception:
        return False

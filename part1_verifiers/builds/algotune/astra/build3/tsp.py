"""Self-contained validator for tsp."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

from ortools.sat.python import cp_model


def _validate(problem, solution):
    distances = np.asarray(problem)
    n = len(distances)
    tour = _integers(solution, (n + 1,))
    if not np.all((tour >= 0) & (tour < n)):
        return False
    if tour[0] != tour[-1] or len(np.unique(tour[:-1])) != n:
        return False
    value = sum(int(distances[tour[i], tour[i + 1]]) for i in range(n))
    if n == 1:
        return True
    model = cp_model.CpModel()
    arcs = [(i, j, model.NewBoolVar(f"e_{i}_{j}")) for i in range(n) for j in range(n) if i != j]
    model.AddCircuit(arcs)
    model.Add(sum(int(distances[i, j]) * edge for i, j, edge in arcs) < value)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.log_search_progress = False
    # Costs are integers: infeasibility of a strictly cheaper tour proves optimality.
    return solver.Solve(model) == cp_model.INFEASIBLE


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


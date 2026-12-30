"""Standalone solution validator for tsp."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


from ortools.sat.python import cp_model


def _validate(problem, solution):
    D = np.asarray(problem)
    n = len(D)
    tour = _indices(solution, (n+1,), n)
    if tour[0] != tour[-1] or len(set(tour[:-1].tolist())) != n:
        return False
    cost = sum(int(D[u, v]) for u, v in zip(tour[:-1], tour[1:]))
    if n <= 1:
        return True
    # Prove that no strictly cheaper tour exists; any optimal orientation/start is valid.
    model = cp_model.CpModel()
    arcs = [(i, j, model.new_bool_var(f'e{i}_{j}')) for i in range(n) for j in range(n) if i != j]
    model.add_circuit(arcs)
    model.add(sum(int(D[i, j])*x for i, j, x in arcs) <= cost-1)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    return solver.solve(model) == cp_model.INFEASIBLE

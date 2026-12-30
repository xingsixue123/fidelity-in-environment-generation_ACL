"""Validator for tsp (asymmetric distance matrix).

The answer is a closed tour: a list of n + 1 city indices whose first and last entries are equal and whose first n
entries are a permutation of 0..n-1 (any start city and the given direction; the reference starts at 0). It is
accepted iff its length sum_i D[t_i][t_{i+1}] equals the optimal tour length (<= optimum + 1e-9 relative).
The optimum is proven with OR-tools CP-SAT (AddCircuit, the reference's model, warm-started with the submitted
tour); if the tour already attains the assignment-problem lower bound it is accepted without CP-SAT.
"""
import math
import numbers
import warnings

import numpy as np
from scipy.optimize import linear_sum_assignment

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False



def _optimal_length(D, hint_succ):
    from ortools.sat.python import cp_model
    n = D.shape[0]
    integral = bool(np.all(D == np.round(D)))
    scale = 1.0 if integral else 1e6
    Di = np.round(D * scale).astype(np.int64)
    model = cp_model.CpModel()
    x = {}
    for i in range(n):
        for j in range(n):
            if i != j:
                x[i, j] = model.NewBoolVar(f"x{i}_{j}")
    model.AddCircuit([(i, j, v) for (i, j), v in x.items()])
    model.Minimize(sum(int(Di[i, j]) * v for (i, j), v in x.items()))
    for (i, j), v in x.items():
        model.AddHint(v, 1 if hint_succ[i] == j else 0)
    solver = cp_model.CpSolver()
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    if status != cp_model.OPTIMAL:
        return None
    return float(solver.ObjectiveValue()) / scale, integral


def _check(problem, solution):
    D = np.asarray(problem, dtype=np.float64)
    if D.ndim != 2 or D.shape[0] != D.shape[1] or not np.all(np.isfinite(D)):
        return False
    n = D.shape[0]
    if isinstance(solution, dict):
        return False
    tour = _as_int_array(solution, ndim=1)
    if tour is None:
        return False
    if n <= 1:
        return tour.size in (1, 2) and bool(np.all(tour == 0))
    if tour.size != n + 1 or tour[0] != tour[-1]:
        return False
    body = tour[:-1]
    if np.any(body < 0) or np.any(body >= n) or np.unique(body).size != n:
        return False
    length = float(D[tour[:-1], tour[1:]].sum())

    # quick certificate: assignment-problem lower bound
    Dap = D.copy()
    np.fill_diagonal(Dap, np.max(np.abs(D)) * (n + 1) + 1.0)
    r, c = linear_sum_assignment(Dap)
    lb = float(Dap[r, c].sum())
    tol = 1e-9 * max(1.0, abs(lb))
    if length <= lb + tol:
        return True

    succ = np.empty(n, dtype=np.int64)
    succ[tour[:-1]] = tour[1:]
    res = _optimal_length(D, succ)
    if res is None:
        return False
    opt, integral = res
    if integral:
        return length <= opt + 1e-9 * max(1.0, abs(opt))
    return length <= opt + 1e-6 * max(1.0, abs(opt)) + n * 1e-6

"""Validator for the shortest_path_dijkstra task.

Solution: {"distance_matrix": D} (n x n) with the all-pairs shortest path lengths of the undirected
graph given in CSR form.  Unreachable pairs must be None or +inf.  Distances are compared with
scipy.sparse.csgraph.shortest_path (method 'D', directed=False), which is exactly the reference.
"""
import numbers

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph

RTOL = 1e-9
ATOL = 1e-9


def _check(problem, solution):
    shape = tuple(int(s) for s in problem["shape"])
    if len(shape) != 2 or shape[0] != shape[1]:
        return False
    n = shape[0]
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    raw = solution["distance_matrix"]
    if raw is None or isinstance(raw, (str, bytes, dict)):
        return False

    graph = scipy.sparse.csr_matrix(
        (np.asarray(problem["data"], dtype=float), np.asarray(problem["indices"]), np.asarray(problem["indptr"])),
        shape=shape)
    ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)

    # Convert: None -> nan (marker), numbers -> float.  Anything else is rejected.
    try:
        arr = np.asarray(raw)
    except Exception:
        return False
    if arr.dtype.kind in "iuf":
        D = arr.astype(np.float64)
        none_mask = None
    elif arr.dtype.kind == "O":
        if arr.shape != (n, n):
            # ragged lists etc.
            return False
        flat = arr.ravel()
        vals = np.empty(flat.shape, dtype=np.float64)
        none_mask = np.zeros(flat.shape, dtype=bool)
        for i, e in enumerate(flat):
            if e is None:
                none_mask[i] = True
                vals[i] = np.inf
            elif isinstance(e, (bool, np.bool_)):
                return False
            elif isinstance(e, (numbers.Real, np.integer, np.floating)):
                vals[i] = float(e)
            else:
                return False
        D = vals.reshape(n, n)
    else:
        return False
    if D.shape != (n, n):
        return False
    if np.any(np.isnan(D)):
        return False      # NaN is not an accepted marker (use None or inf)

    ref_inf = np.isinf(ref)
    sol_inf = np.isposinf(D)
    if np.any(np.isneginf(D)):
        return False
    if np.any(ref_inf != sol_inf):
        return False
    fin = ~ref_inf
    if not np.all(np.abs(D[fin] - ref[fin]) <= ATOL + RTOL * np.abs(ref[fin])):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

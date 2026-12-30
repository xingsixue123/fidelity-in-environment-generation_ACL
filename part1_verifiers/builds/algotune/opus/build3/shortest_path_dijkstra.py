"""Validator for the shortest_path_dijkstra task.

Accepted: {"distance_matrix": D} with D an n x n array (list of lists or numpy array) whose entries are numbers,
and unreachable pairs given as None or +inf. D must equal the all-pairs shortest-path distances of the undirected
graph (computed with scipy.sparse.csgraph.shortest_path, Dijkstra, directed=False):
the unreachable pattern must match exactly and finite entries must agree to 1e-9 relative/absolute.
"""
import numbers

import numpy as np
import scipy.sparse
import scipy.sparse.csgraph


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _is_num(v):
    if v is None:
        return True
    if isinstance(v, (bool, np.bool_)):
        return False
    return isinstance(v, (numbers.Real, np.integer, np.floating))


_OK_TYPES = {float, int, type(None), np.float64, np.float32, np.float16, np.int64, np.int32, np.int16,
             np.int8, np.uint64, np.uint32, np.uint16, np.uint8}


def _row_to_float(row, n):
    if isinstance(row, np.ndarray):
        if row.shape != (n,):
            return None
        if row.dtype.kind in "iuf":
            return row.astype(np.float64)
        if row.dtype.kind != "O":
            return None
        row = row.tolist()
    if not isinstance(row, (list, tuple)) or len(row) != n:
        return None
    types = set(map(type, row))
    if not types <= _OK_TYPES:
        if not all(_is_num(v) for v in row):
            return None
    if type(None) in types:
        return np.array([np.inf if v is None else float(v) for v in row], dtype=np.float64)
    return np.array(row, dtype=np.float64)


def _parse(dm, n):
    if isinstance(dm, np.ndarray):
        if dm.shape != (n, n):
            return None
        if dm.dtype.kind in "iuf":
            a = dm.astype(np.float64)
        elif dm.dtype.kind == "O":
            rows = [_row_to_float(r, n) for r in dm]
            if any(r is None for r in rows):
                return None
            a = np.vstack(rows) if n else np.zeros((0, 0))
        else:
            return None
    elif isinstance(dm, (list, tuple)):
        if len(dm) != n:
            return None
        rows = []
        for r in dm:
            fr = _row_to_float(r, n)
            if fr is None:
                return None
            rows.append(fr)
        a = np.vstack(rows) if n else np.zeros((0, 0))
    else:
        return None
    if a.shape != (n, n) or np.any(np.isnan(a)):
        return None
    return a


def _check(problem, solution):
    shape = tuple(int(x) for x in problem["shape"])
    n = shape[0]
    graph = scipy.sparse.csr_matrix(
        (np.asarray(problem["data"], dtype=np.float64), np.asarray(problem["indices"]), np.asarray(problem["indptr"])),
        shape=shape)
    if not isinstance(solution, dict) or "distance_matrix" not in solution:
        return False
    D = _parse(solution["distance_matrix"], n)
    if D is None:
        return False
    ref = scipy.sparse.csgraph.shortest_path(csgraph=graph, method="D", directed=False)
    ref_inf = np.isinf(ref)
    sol_inf = np.isinf(D)
    if np.any(D[sol_inf] < 0):
        return False
    if not np.array_equal(ref_inf, sol_inf):
        return False
    fin = ~ref_inf
    diff = np.abs(D[fin] - ref[fin])
    return bool(np.all(diff <= 1e-9 * np.maximum(1.0, np.abs(ref[fin]))))

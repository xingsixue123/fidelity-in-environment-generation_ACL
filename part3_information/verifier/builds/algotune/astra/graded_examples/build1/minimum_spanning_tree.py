"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


def _check(problem, solution):
    n = problem['num_nodes']
    rows = solution['mst_edges']
    if not isinstance(rows, list):
        return False
    lookup = {(min(u, v), max(u, v)): w for u, v, w in problem['edges']}
    def new_dsu():
        parent = list(range(n))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def union(u, v):
            a, b = find(u), find(v)
            if a == b:
                return False
            parent[a] = b
            return True
        return union
    union = new_dsu()
    expected_cost, count = 0.0, 0
    for (u, v), w in sorted(lookup.items(), key=lambda item: item[1]):
        if union(u, v):
            expected_cost += w
            count += 1
    if len(rows) != count:
        return False
    union = new_dsu()
    cost, previous = 0.0, (-1, -1)
    for edge in rows:
        if not isinstance(edge, (list, tuple)) or len(edge) != 3:
            return False
        u, v = _ints(edge[:2], (2,))
        u, v = int(u), int(v)
        w = _real(edge[2], ()).item()
        if not (0 <= u < n and 0 <= v < n):
            return False
        key = (min(u, v), max(u, v))
        if key < previous or key not in lookup or not union(u, v):
            return False
        previous = key
        if not np.isclose(w, lookup[key], rtol=1e-8, atol=1e-10):
            return False
        cost += lookup[key]
    return abs(cost - expected_cost) <= 1e-8 * max(1, abs(expected_cost))

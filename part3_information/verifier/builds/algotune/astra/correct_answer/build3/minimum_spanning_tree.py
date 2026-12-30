"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))



def _union_find(n):
    parent = list(range(n))
    def root(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    def join(u, v):
        u, v = root(u), root(v)
        if u == v:
            return False
        parent[u] = v
        return True
    return join


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        available = {}
        for u, v, w in problem["edges"]:
            key = tuple(sorted((int(u), int(v))))
            available[key] = min(float(w), available.get(key, float("inf")))
        join = _union_find(n)
        optimum, count = 0.0, 0
        for (u, v), w in sorted(available.items(), key=lambda item: item[1]):
            if join(u, v):
                optimum += w
                count += 1
        rows = solution["mst_edges"]
        if len(rows) != count:
            return False
        join = _union_find(n)
        weight = 0.0
        for row in rows:
            edge = _array(row, (3,))
            u, v = _indices(np.asarray(row, dtype=object)[:2], (2,)).tolist()
            if not 0 <= u < n or not 0 <= v < n or not join(u, v):
                return False
            key = tuple(sorted((u, v)))
            if key not in available or abs(edge[2] - available[key]) > 1e-8 + 1e-7 * abs(available[key]):
                return False
            weight += available[key]
        return bool(abs(weight - optimum) <= 1e-8 + 1e-9 * abs(optimum))
    except Exception:
        return False

"""Self-contained validator for minimum_spanning_tree."""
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

def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    n = int(problem["num_nodes"])
    raw = solution["mst_edges"]
    rows = np.asarray(raw)
    if rows.size == 0:
        if rows.shape not in ((0,), (0, 3)):
            return False
        rows = np.empty((0, 3))
    rows = _array(rows)
    if rows.ndim != 2 or rows.shape[1] != 3:
        return False
    endpoints = _integers(rows[:, :2])
    if not np.all((endpoints >= 0) & (endpoints < n)):
        return False
    edges = {}
    for u, v, w in problem["edges"]:
        key = tuple(sorted((int(u), int(v))))
        edges[key] = min(float(w), edges.get(key, float("inf")))

    def root(parent, u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    parent = list(range(n))
    weight = 0.0
    for (u, v), w in zip(endpoints, rows[:, 2]):
        key = tuple(sorted((int(u), int(v))))
        if key not in edges or not abs(w - edges[key]) <= 1e-9 + 1e-7 * abs(edges[key]):
            return False
        ru, rv = root(parent, int(u)), root(parent, int(v))
        if ru == rv:
            return False
        parent[ru] = rv
        weight += edges[key]
    refparent = list(range(n))
    optimum, count = 0.0, 0
    for (u, v), w in sorted(edges.items(), key=lambda item: item[1]):
        ru, rv = root(refparent, u), root(refparent, v)
        if ru != rv:
            refparent[ru] = rv
            optimum += w
            count += 1
    # An acyclic subset of this cardinality spans every original component.
    return len(rows) == count and abs(weight - optimum) <= 1e-9 + 1e-8 * abs(optimum)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


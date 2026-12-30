"""Standalone solution validator for minimum_spanning_tree."""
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


def _validate(problem, solution):
    n = int(problem['num_nodes'])
    raw = solution['mst_edges']
    if not isinstance(raw, list) or not all(isinstance(e, list) and len(e) == 3 for e in raw):
        return False
    edges = {}
    for u, v, w in problem['edges']:
        edges[min(int(u), int(v)), max(int(u), int(v))] = float(w)
    def dsu():
        p = list(range(n))
        def find(x):
            while p[x] != x:
                p[x] = p[p[x]]
                x = p[x]
            return x
        def join(a, b):
            a, b = find(a), find(b)
            if a == b:
                return False
            p[a] = b
            return True
        return join
    join = dsu()
    cost = 0.
    for e in raw:
        uv = _indices(e[:2], (2,), n)
        u, v = map(int, uv)
        key = (min(u, v), max(u, v))
        weight = float(_array(e[2], ()))
        if key not in edges or abs(weight-edges[key]) > 1e-9 + 1e-7*abs(edges[key]) or not join(u, v):
            return False
        cost += edges[key]
    join = dsu()
    optimum, count = 0., 0
    for (u, v), w in sorted(edges.items(), key=lambda e: e[1]):
        if join(u, v):
            optimum += w
            count += 1
    # Some generated graphs are disconnected: require a minimum spanning forest.
    return len(raw) == count and abs(cost-optimum) <= 1e-8 * max(1., abs(optimum))

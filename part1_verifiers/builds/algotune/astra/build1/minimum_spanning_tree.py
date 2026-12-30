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


class _DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1]*n

    def root(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def join(self, a, b):
        a, b = self.root(a), self.root(b)
        if a == b:
            return False
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]
        return True


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edge_weights = {}
        for a, b, weight in problem["edges"]:
            key = (min(a,b), max(a,b))
            edge_weights[key] = min(float(weight), edge_weights.get(key, float("inf")))
        reference = _DSU(n)
        optimum, required = 0., 0
        for (a,b), w in sorted(edge_weights.items(), key=lambda item: item[1]):
            if reference.join(a,b):
                optimum += w
                required += 1
        submitted = solution["mst_edges"]
        if len(submitted) != required:
            return False
        forest = _DSU(n)
        cost = 0.
        for row in submitted:
            if len(row) != 3:
                return False
            ends = _ints(row[:2], 0, n)
            if ends.shape != (2,):
                return False
            a, b = map(int, ends)
            w = _real(row[2])
            if w.shape != ():
                return False
            actual = edge_weights.get((min(a,b), max(a,b)))
            if actual is None or abs(float(w)-actual) > 1e-9 + 1e-7*abs(actual):
                return False
            if not forest.join(a,b):
                return False
            cost += actual
        # Acyclic original edges with this cardinality span every component.
        return bool(abs(cost-optimum) <= 1e-8 + 1e-10*abs(optimum))
    except Exception:
        return False

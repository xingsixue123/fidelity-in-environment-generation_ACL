"""Validate a minimum spanning forest, including input edge membership."""
import numpy as np



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

class _UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def join(self, u, v):
        u, v = self.find(u), self.find(v)
        if u == v:
            return False
        if self.rank[u] < self.rank[v]:
            u, v = v, u
        self.parent[v] = u
        if self.rank[u] == self.rank[v]:
            self.rank[u] += 1
        return True


def is_solution(problem, solution) -> bool:
    try:
        n = problem['num_nodes']
        edges = {}
        for u, v, w in problem['edges']:
            key = tuple(sorted((int(u), int(v))))
            edges[key] = min(float(w), edges.get(key, np.inf))
        raw = _numeric(solution['mst_edges'])
        if raw.size == 0 and raw.shape == (0,):
            raw = raw.reshape(0, 3)
        if raw.ndim != 2 or raw.shape[1] != 3 or raw.dtype.kind not in 'iuf' or not np.isfinite(raw).all():
            return False
        submitted_uf = _UnionFind(n)
        total = 0.0
        for u, v, weight in raw:
            if u != int(u) or v != int(v) or not (0 <= u < n and 0 <= v < n):
                return False
            u, v = int(u), int(v)
            key = tuple(sorted((u, v)))
            if key not in edges or not np.isclose(weight, edges[key], rtol=1e-7, atol=1e-9):
                return False
            if not submitted_uf.join(u, v):
                return False
            total += edges[key]
        optimal_uf = _UnionFind(n)
        optimum = 0.0
        count = 0
        for (u, v), weight in sorted(edges.items(), key=lambda item: item[1]):
            if optimal_uf.join(u, v):
                optimum += weight
                count += 1
        return bool(len(raw) == count and abs(total - optimum) <= 1e-9 + 1e-8 * abs(optimum))
    except Exception:
        return False

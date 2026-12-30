"""Self-contained validator for minimum_spanning_tree."""

import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def _find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['num_nodes'])
        available = {}
        for u, v, w in problem['edges']:
            key = tuple(sorted((int(u), int(v))))
            available.setdefault(key, []).append(float(w))
        raw = solution['mst_edges']
        edges = _real(raw)
        if edges.shape == (0,):
            edges = edges.reshape(0, 3)
        if edges.ndim != 2 or edges.shape[1] != 3:
            return False
        ids = _indices(edges[:, :2])
        if np.any(ids < 0) or np.any(ids >= n):
            return False
        parent = list(range(n))
        cost = 0.
        for (u, v), edge in zip(ids, edges):
            a, b = _find(parent, int(u)), _find(parent, int(v))
            if a == b:
                return False
            weights = available.get(tuple(sorted((int(u), int(v)))), [])
            matches = [w for w in weights if abs(edge[2] - w) <= 1e-9 * max(1., abs(w))]
            if not matches:
                return False
            parent[a] = b
            cost += min(matches)
        parent = list(range(n))
        optimum = 0.
        count = 0
        for (u, v), w in sorted(((key, min(ws)) for key, ws in available.items()), key=lambda x: x[1]):
            a, b = _find(parent, u), _find(parent, v)
            if a != b:
                parent[a] = b
                optimum += w
                count += 1
        return bool(len(edges) == count and abs(cost - optimum) <= 1e-9 * max(1., abs(optimum)))
    except Exception:
        return False

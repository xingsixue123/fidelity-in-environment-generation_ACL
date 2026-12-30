"""Standalone solution validator for minimum_spanning_tree."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _indices(value, shape, upper):
    a = _real(value, shape)
    if np.any(a < 0) or np.any(a >= upper) or np.any(a != np.floor(a)):
        raise ValueError("invalid indices")
    return a.astype(np.int64)


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = problem["edges"]
        submitted = solution["mst_edges"]
        if not isinstance(submitted, (list, tuple, np.ndarray)):
            return False
        raw = np.asarray(submitted)
        if len(submitted) == 0:
            if raw.shape not in ((0,), (0, 3)):
                return False
            output = np.empty((0, 3))
        else:
            output = _real(submitted, (len(submitted), 3))
        indices = _indices(output[:, :2], (len(output), 2), n)
        # Union-find establishes acyclicity and spanning in every input component.
        def find(parent, a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        available = {}
        for u, v, w in edges:
            key = (min(u, v), max(u, v))
            available.setdefault(key, []).append(float(w))
        parent = list(range(n))
        actual = 0.0
        for (u, v), (_, _, reported) in zip(indices, output):
            key = (min(int(u), int(v)), max(int(u), int(v)))
            if key not in available:
                return False
            weights = available[key]
            matches = [w for w in weights if abs(w-reported) <= 1e-9 * max(1.0, abs(w))]
            if not matches:
                return False
            ru, rv = find(parent, int(u)), find(parent, int(v))
            if ru == rv:
                return False
            parent[ru] = rv
            actual += matches[0]
        ref_parent = list(range(n))
        count, optimum = 0, 0.0
        for u, v, w in sorted(edges, key=lambda e: e[2]):
            ru, rv = find(ref_parent, u), find(ref_parent, v)
            if ru != rv:
                ref_parent[ru] = rv
                count += 1
                optimum += w
        # A forest of this cardinality using only original edges spans each component.
        return bool(len(output) == count and
                    abs(actual-optimum) <= 1e-9 * max(1.0, abs(optimum)))
    except Exception:
        return False

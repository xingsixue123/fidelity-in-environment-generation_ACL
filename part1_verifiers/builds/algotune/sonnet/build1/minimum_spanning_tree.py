"""Validator for minimum_spanning_tree: the returned edges must be edges of the graph (weights matching), form a
spanning forest of the graph (a spanning tree if connected; acyclic and connecting exactly what the graph connects),
without duplicates, and have minimum total weight. Order of the edges / orientation of (u, v) is not enforced."""
import math
import numpy as np


def _find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def _as_int(v):
    if isinstance(v, (bool, np.bool_)):
        raise ValueError('bool')
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return int(v)
    raise ValueError('not int')


def is_solution(problem, solution):
    try:
        n = int(problem['num_nodes'])
        edges = problem['edges']
        # reference: Kruskal over the input edges (minimum spanning forest)
        parent = list(range(n))
        best = {}
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            key = (min(u, v), max(u, v))
            if u != v and (key not in best or w < best[key]):
                best[key] = w
        ref_weight = 0.0
        ref_count = 0
        for (u, v), w in sorted(best.items(), key=lambda kv: (kv[1], kv[0])):
            ru, rv = _find(parent, u), _find(parent, v)
            if ru != rv:
                parent[ru] = rv
                ref_weight += w
                ref_count += 1
        allw = {}
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            allw.setdefault((min(u, v), max(u, v)), []).append(w)

        if not isinstance(solution, dict) or 'mst_edges' not in solution:
            return False
        mst = solution['mst_edges']
        if isinstance(mst, np.ndarray):
            mst = mst.tolist()
        if not hasattr(mst, '__len__') or len(mst) != ref_count:
            return False
        parent2 = list(range(n))
        seen = set()
        total = 0.0
        for e in mst:
            if len(e) != 3:
                return False
            u, v = _as_int(e[0]), _as_int(e[1])
            w = e[2]
            if isinstance(w, (bool, np.bool_)) or not isinstance(w, (int, float, np.integer, np.floating)):
                return False
            w = float(w)
            if not math.isfinite(w) or u == v or not (0 <= u < n) or not (0 <= v < n):
                return False
            key = (min(u, v), max(u, v))
            if key in seen or key not in allw:
                return False
            seen.add(key)
            # weight must be the weight of an actual edge between u and v
            cands = allw[key]
            if not any(abs(w - c) <= 1e-9 * max(1.0, abs(c)) for c in cands):
                return False
            ru, rv = _find(parent2, u), _find(parent2, v)
            if ru == rv:
                return False  # cycle
            parent2[ru] = rv
            total += min(cands, key=lambda c: abs(c - w))
        # same connectivity as the graph and minimum weight
        return bool(total <= ref_weight + 1e-9 * max(1.0, abs(ref_weight)))
    except Exception:
        return False

import math
import numbers

import numpy as np


def _is_real_number(x):
    """Plain python / numpy scalar numbers only (no bool, no arrays, no strings)."""
    if isinstance(x, (bool, np.bool_)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating)) and not isinstance(x, np.ndarray)


def _find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        edges = problem["edges"]

        # ---------- the instance: best (minimum) weight per undirected pair, ignoring self loops
        best = {}
        parent = list(range(num_nodes))
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            if key not in best or w < best[key]:
                best[key] = w
        order = sorted(best.items(), key=lambda kv: kv[1])
        n_forest = 0
        opt_total = 0.0
        for (u, v), w in order:  # Kruskal: optimal spanning forest weight and number of components
            ru, rv = _find(parent, u), _find(parent, v)
            if ru != rv:
                parent[ru] = rv
                n_forest += 1
                opt_total += w

        # ---------- the answer: {"mst_edges": [[u, v, w], ...]}
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        mst = solution["mst_edges"]
        if not isinstance(mst, (list, tuple)):  # numpy arrays etc. are not accepted
            return False
        if len(mst) != n_forest:  # a spanning tree (forest) has exactly this many edges
            return False

        uf = list(range(num_nodes))
        total = 0.0
        seen = set()
        for e in mst:
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v, w = e
            if not (_is_real_number(u) and _is_real_number(v) and _is_real_number(w)):
                return False
            fu, fv, fw = float(u), float(v), float(w)
            if not (math.isfinite(fu) and math.isfinite(fv) and math.isfinite(fw)):
                return False
            if fu != int(fu) or fv != int(fv):  # node ids must be integral
                return False
            iu, iv = int(fu), int(fv)
            if not (0 <= iu < num_nodes and 0 <= iv < num_nodes) or iu == iv:
                return False
            key = (iu, iv) if iu < iv else (iv, iu)
            if key in seen:  # same edge twice
                return False
            seen.add(key)
            if key not in best:  # must be an edge of the graph
                return False
            ww = best[key]
            # reported weight must be the graph's weight for that edge
            if abs(fw - ww) > 1e-9 * max(1.0, abs(ww)):
                return False
            ru, rv = _find(uf, iu), _find(uf, iv)
            if ru == rv:  # cycle
                return False
            uf[ru] = rv
            total += ww

        # n_forest edges, acyclic, taken from the graph => spanning forest with the same components as the graph.
        # Minimality:
        return total <= opt_total + 1e-9 * max(1.0, abs(opt_total))
    except Exception:
        return False

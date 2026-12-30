import math
import numpy as np


def _is_int(x):
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _is_real(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = problem["edges"]

        # ---- format of the answer ------------------------------------------------------------
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        sol_edges = solution["mst_edges"]
        if not isinstance(sol_edges, (list, tuple)):
            return False

        # ---- the graph: edge weights per unordered pair, minimum spanning forest weight -----------
        wmap = {}
        kedges = []
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if u == v:
                continue
            a, b = (u, v) if u < v else (v, u)
            wmap.setdefault((a, b), []).append(w)
            kedges.append((w, a, b))
        kedges.sort()

        def make_uf():
            parent = list(range(n))

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x
            return parent, find

        parent, find = make_uf()
        opt_w = []
        for w, a, b in kedges:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb
                opt_w.append(w)
        n_tree_edges = len(opt_w)  # = n - (number of components)
        opt_total = math.fsum(opt_w)

        if len(sol_edges) != n_tree_edges:
            return False

        # ---- validate the submitted edges ---------------------------------------------------------
        parent, find = make_uf()
        used = set()
        ws = []
        for e in sol_edges:
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v, w = e
            if not (_is_int(u) and _is_int(v) and _is_real(w)):
                return False
            u, v, w = int(u), int(v), float(w)
            if not math.isfinite(w) or not (0 <= u < n) or not (0 <= v < n) or u == v:
                return False
            key = (u, v) if u < v else (v, u)
            if key in used:
                return False
            used.add(key)
            cand = wmap.get(key)
            if not cand:
                return False  # not an edge of the graph
            best = min(cand, key=lambda x: abs(x - w))
            if abs(best - w) > 1e-9 + 1e-9 * abs(best):
                return False  # reported weight does not belong to this edge
            ra, rb = find(u), find(v)
            if ra == rb:
                return False  # cycle
            parent[ra] = rb
            ws.append(best)

        # n_tree_edges edges, acyclic => spanning forest with the same number of components
        total = math.fsum(ws)
        return bool(total <= opt_total + 1e-9 * max(1.0, abs(opt_total)))
    except Exception:
        return False

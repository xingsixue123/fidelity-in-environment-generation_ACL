"""Validator for the minimum spanning tree task."""
import numpy as np
import networkx as nx


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _reference(problem):
    num_nodes = int(problem['num_nodes'])
    G = nx.Graph()
    G.add_nodes_from(range(num_nodes))
    for e in problem['edges']:
        u, v, w = e
        G.add_edge(int(u), int(v), weight=float(w))
    rows = []
    for u, v, data in nx.minimum_spanning_edges(G, data=True):
        if u > v:
            u, v = v, u
        rows.append([int(u), int(v), float(data['weight'])])
    rows.sort(key=lambda r: (r[0], r[1]))
    return num_nodes, rows


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'num_nodes' not in problem or 'edges' not in problem:
            return False
        if not isinstance(solution, dict) or 'mst_edges' not in solution:
            return False
        raw = solution['mst_edges']
        if not _is_seq(raw):
            return False
        num_nodes, ref = _reference(problem)
        if len(raw) != len(ref):
            return False
        parsed = []
        for row in raw:
            if not _is_seq(row):
                return False
            vals = list(row)
            if len(vals) != 3:
                return False
            uu, vv, ww = vals
            if any(isinstance(q, (bool, np.bool_)) for q in (uu, vv, ww)):
                return False
            if not all(isinstance(q, (int, float, np.integer, np.floating))
                       for q in (uu, vv, ww)):
                return False
            try:
                fu = float(uu)
                fv = float(vv)
                fw = float(ww)
            except Exception:
                return False
            if not (np.isfinite(fu) and np.isfinite(fv) and np.isfinite(fw)):
                return False
            iu = int(round(fu))
            iv = int(round(fv))
            if abs(fu - iu) > 1e-9 or abs(fv - iv) > 1e-9:
                return False
            parsed.append([iu, iv, fw])
        # Exact agreement with the reference, including tie-breaking and weights.
        if len(parsed) != len(ref):
            return False
        for got, want in zip(parsed, ref):
            if got[0] != want[0] or got[1] != want[1]:
                return False
            if not (got[2] == want[2]):
                return False
        return True
    except Exception:
        return False

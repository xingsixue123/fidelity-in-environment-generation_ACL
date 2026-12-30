"""Validator for minimum_spanning_tree.

mst_edges: list of [u, v, w].  Every entry must be an actual edge of the input graph (u,v either orientation; weight equal to
that edge's weight), no edge used twice, the chosen edges must be acyclic and connect exactly the same components as the input
graph (so a spanning tree if the graph is connected, a spanning forest otherwise - networkx's reference returns a forest for
disconnected inputs), and the total weight must equal the MST weight (Kruskal, relative tolerance 1e-9).
Order of the list / orientation of (u, v) is not enforced.
"""
import numpy as np


def _find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def _check(problem, solution):
    N = int(problem["num_nodes"])
    edges = problem["edges"]
    if not isinstance(solution, dict) or "mst_edges" not in solution:
        return False
    sel = solution["mst_edges"]
    if isinstance(sel, (str, bytes, dict)) or sel is None:
        return False

    # input graph: unordered pair -> list of weights (parallel edges possible)
    emap = {}
    pairs = []
    for e in edges:
        u, v, w = int(e[0]), int(e[1]), float(e[2])
        if u == v:
            continue
        key = (u, v) if u < v else (v, u)
        emap.setdefault(key, []).append(w)
        pairs.append((w, key[0], key[1]))

    # Kruskal for the reference weight and number of components
    pairs.sort()
    parent = list(range(N))
    ref_w = 0.0
    ref_cnt = 0
    for w, u, v in pairs:
        ru, rv = _find(parent, u), _find(parent, v)
        if ru != rv:
            parent[ru] = rv
            ref_w += w
            ref_cnt += 1
    comp_ref = [_find(parent, x) for x in range(N)]

    sel_list = list(sel) if not isinstance(sel, np.ndarray) else sel.tolist()
    if len(sel_list) != ref_cnt:
        return False
    parent2 = list(range(N))
    used = set()
    total = 0.0
    for e in sel_list:
        if isinstance(e, (str, bytes, dict)) or len(e) != 3:
            return False
        uf, vf, wf = float(e[0]), float(e[1]), float(e[2])
        if not (np.isfinite(uf) and np.isfinite(vf) and np.isfinite(wf)):
            return False
        if uf != int(uf) or vf != int(vf):
            return False
        u, v = int(uf), int(vf)
        if not (0 <= u < N and 0 <= v < N) or u == v:
            return False
        key = (u, v) if u < v else (v, u)
        if key in used or key not in emap:
            return False
        if not any(abs(wf - w) <= 1e-9 * max(1.0, abs(w)) for w in emap[key]):
            return False
        used.add(key)
        total += wf
        ru, rv = _find(parent2, u), _find(parent2, v)
        if ru == rv:
            return False  # cycle
        parent2[ru] = rv
    # same connectivity as the graph
    comp_sol = [_find(parent2, x) for x in range(N)]
    m1, m2 = {}, {}
    for a, b in zip(comp_ref, comp_sol):
        if m1.setdefault(a, b) != b or m2.setdefault(b, a) != a:
            return False
    return abs(total - ref_w) <= 1e-9 * max(1.0, abs(ref_w))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

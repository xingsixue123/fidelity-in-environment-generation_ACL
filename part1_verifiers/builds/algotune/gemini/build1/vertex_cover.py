"""Validator for the vertex_cover task."""

from __future__ import annotations

import numpy as np
from pysat.solvers import Solver


def _parse_int_1d(obj) -> list[int] | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if np.issubdtype(obj.dtype, np.integer):
            return [int(v) for v in obj.tolist()]
        if obj.dtype == object:
            out = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                    return None
                out.append(int(v))
            return out
        return None

    out = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def is_solution(problem, solution) -> bool:
    """Validate minimum vertex cover: distinct valid vertices, covers all edges, minimum cardinality."""
    try:
        if not isinstance(problem, (list, tuple, np.ndarray)):
            return False
        adj = np.asarray(problem)
        if adj.ndim != 2 or adj.shape[0] != adj.shape[1]:
            return False
        if adj.dtype == object or np.iscomplexobj(adj):
            return False
        adj = adj.astype(np.float64, copy=False)
        if not np.all(np.isfinite(adj)):
            return False
        n = adj.shape[0]

        cover = _parse_int_1d(solution)
        if cover is None:
            return False

        # 1. Valid vertex indices in [0, n - 1] with no duplicates.
        if any(v < 0 or v >= n for v in cover):
            return False
        if len(set(cover)) != len(cover):
            return False

        if n == 0:
            return len(cover) == 0

        # Symmetrize adjacency presence (any non-zero entry denotes an undirected edge).
        edges_mat = (adj != 0) | (adj.T != 0)

        # 2. Feasibility: every edge must have at least one endpoint in cover.
        uncovered = np.ones(n, dtype=bool)
        if cover:
            uncovered[cover] = False
        if np.any(edges_mat[np.ix_(uncovered, uncovered)]):
            return False

        # 3. Minimality: no vertex cover of size <= len(cover) - 1 exists.
        k = len(cover)
        if k == 0:
            return True

        upper_edges = np.triu(edges_mat, k=0)
        ei, ej = np.nonzero(upper_edges)
        if ei.size == 0:
            # Graph has no edges -> empty set is the unique minimum cover.
            return k == 0

        with Solver(name="Minicard") as solver:
            for u, v in zip(ei.tolist(), ej.tolist()):
                if u == v:
                    solver.add_clause([u + 1])
                else:
                    solver.add_clause([u + 1, v + 1])
            solver.add_atmost(list(range(1, n + 1)), k - 1)
            smaller_exists = solver.solve()

        return not bool(smaller_exists)
    except Exception:
        return False

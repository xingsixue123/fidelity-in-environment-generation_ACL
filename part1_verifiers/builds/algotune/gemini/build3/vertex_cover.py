"""Validator for vertex_cover."""

from __future__ import annotations

from typing import Any

import numpy as np
from pysat.solvers import Solver


def _parse_int_1d(obj: Any) -> list[int] | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or not np.issubdtype(obj.dtype, np.integer):
            return None
        return [int(v) for v in obj.tolist()]
    out: list[int] = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if isinstance(problem, (list, tuple)) and len(problem) == 0:
            selected = _parse_int_1d(solution)
            return selected is not None and len(selected) == 0

        A = np.asarray(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        if A.size > 0:
            if not (np.issubdtype(A.dtype, np.integer) or np.issubdtype(A.dtype, np.floating) or A.dtype == np.bool_):
                return False
            if np.issubdtype(A.dtype, np.floating) and not np.all(np.isfinite(A)):
                return False
        n = A.shape[0]

        selected = _parse_int_1d(solution)
        if selected is None:
            return False

        # Valid distinct vertex indices in [0, n - 1]
        if any(v < 0 or v >= n for v in selected):
            return False
        cover_set = set(selected)
        if len(cover_set) != len(selected):
            return False

        k = len(selected)
        if n == 0:
            return k == 0

        # 1. Cover feasibility: no edge may have both endpoints outside cover_set
        adj = A != 0
        uncovered = [i for i in range(n) if i not in cover_set]
        if uncovered:
            sub = adj[np.ix_(uncovered, uncovered)]
            if np.any(sub):
                return False

        # 2. Minimality: if k == 0 it is trivially minimum; otherwise verify no cover of size <= k - 1 exists
        if k == 0:
            return True

        with Solver(name="Minicard") as solver:
            # Handle any self-loops (unit clauses)
            for i in range(n):
                if adj[i, i]:
                    solver.add_clause([i + 1])
            # Undirected edges: cover at least one endpoint
            sym_adj = adj | adj.T
            rows, cols = np.nonzero(np.triu(sym_adj, k=1))
            for i, j in zip(rows.tolist(), cols.tolist()):
                solver.add_clause([i + 1, j + 1])
            # Native cardinality constraint: sum(x_i) <= k - 1
            solver.add_atmost(list(range(1, n + 1)), k - 1)
            has_smaller = solver.solve()

        return not bool(has_smaller)
    except Exception:
        return False

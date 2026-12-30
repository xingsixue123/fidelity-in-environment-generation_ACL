import numpy as np
from pysat.card import CardEnc, EncType
from pysat.formula import CNF
from pysat.solvers import Solver


def _has_smaller_cover(edges, n, bound):
    if bound < 0:
        return False
    formula = CNF()
    for u, v in edges:
        formula.append([u + 1] if u == v else [u + 1, v + 1])
    cardinality = CardEnc.atmost(
        lits=list(range(1, n + 1)),
        bound=bound,
        encoding=EncType.seqcounter,
    )
    formula.extend(cardinality.clauses)
    with Solver(name="Minicard") as solver:
        solver.append_formula(formula)
        return bool(solver.solve())


def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem, dtype=float)
        if adjacency.ndim != 2 or adjacency.shape[0] != adjacency.shape[1]:
            return False
        if not np.all(np.isfinite(adjacency)):
            return False
        n = len(adjacency)
        edges = []
        for i in range(n):
            for j in range(i, n):
                if abs(adjacency[i, j]) > 0 or (i != j and abs(adjacency[j, i]) > 0):
                    edges.append((i, j))

        raw = np.asarray(solution)
        if raw.ndim != 1 or raw.dtype.kind not in "iuf":
            return False
        floats = raw.astype(float)
        if not np.all(np.isfinite(floats)):
            return False
        selected = np.rint(floats).astype(np.int64)
        if not np.allclose(floats, selected, rtol=0.0, atol=1e-8):
            return False
        if np.any(selected < 0) or np.any(selected >= n):
            return False
        if len(np.unique(selected)) != len(selected):
            return False
        chosen = set(int(v) for v in selected)
        if any(u not in chosen and v not in chosen for u, v in edges):
            return False

        if len(chosen) == 0:
            return len(edges) == 0
        return not _has_smaller_cover(edges, n, len(chosen) - 1)
    except Exception:
        return False

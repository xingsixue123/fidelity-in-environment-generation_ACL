"""Check edge coverage, then rule out every smaller cover with SAT."""
import numpy as np
from pysat.solvers import Solver



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

def is_solution(problem, solution) -> bool:
    try:
        adjacency = np.asarray(problem)
        n = len(adjacency)
        vertices = _numeric(solution)
        if vertices.ndim != 1 or vertices.dtype.kind not in 'iuf' or not np.isfinite(vertices).all():
            return False
        if np.any(vertices != np.floor(vertices)) or np.any(vertices < 0) or np.any(vertices >= n):
            return False
        vertices = vertices.astype(np.intp)
        if len(np.unique(vertices)) != len(vertices):
            return False
        selected = np.zeros(n, dtype=bool)
        selected[vertices] = True
        edges = list(zip(*np.nonzero(np.triu(adjacency != 0))))
        if any(not (selected[i] or selected[j]) for i, j in edges):
            return False
        if len(vertices) == 0:
            return True
        clauses = [[int(i)+1, int(j)+1] for i, j in edges]
        with Solver(name='Minicard', bootstrap_with=clauses) as solver:
            solver.add_atmost(list(range(1, n+1)), len(vertices)-1)
            return bool(not solver.solve())
    except Exception:
        return False

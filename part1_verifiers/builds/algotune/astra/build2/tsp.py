"""Validate a closed Hamiltonian tour and prove no cheaper tour exists."""
import numpy as np
from ortools.sat.python import cp_model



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
        distances = np.asarray(problem)
        n = len(distances)
        path = _numeric(solution)
        if path.shape != (n+1,) or path.dtype.kind not in 'iuf' or not np.isfinite(path).all():
            return False
        if np.any(path != np.floor(path)) or np.any(path < 0) or np.any(path >= n):
            return False
        path = path.astype(np.intp)
        if path[0] != path[-1] or len(np.unique(path[:-1])) != n:
            return False
        value = sum(int(distances[u, v]) for u, v in zip(path[:-1], path[1:]))
        if n == 1:
            return True
        model = cp_model.CpModel()
        arcs = [(i, j, model.NewBoolVar(f'x_{i}_{j}')) for i in range(n) for j in range(n) if i != j]
        model.AddCircuit(arcs)
        model.Add(sum(int(distances[i, j]) * variable for i, j, variable in arcs) <= value - 1)
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 0
        return bool(solver.Solve(model) == cp_model.INFEASIBLE)
    except Exception:
        return False

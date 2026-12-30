"""Standalone solution validator; see DECISIONS.md for the acceptance contract."""
import numpy as np

# Only materialized, ordinary data may enter NumPy conversion. In particular,
# do not execute a submitted object's __array__, __float__, or iterator hooks.
_SCALARS = {int, float, complex, bool, str, bytes, type(None)}
_SCALARS.update(t for t in np.sctypeDict.values() if isinstance(t, type))

def _plain(x):
    t = type(x)
    if t in _SCALARS:
        return True
    if t is np.ndarray:
        return x.dtype.kind in 'biufcUS' or (x.dtype.kind == 'O' and all(_plain(v) for v in x.flat))
    if t in (list, tuple):
        return all(_plain(v) for v in x)
    if t is dict:
        return all(type(k) is str and _plain(v) for k, v in x.items())
    return False

def _array(x, *, complex_ok=False, nonfinite=False):
    a = np.asarray(x)
    if a.dtype.kind == 'O':
        allowed = (int, float, bool, complex) if complex_ok else (int, float, bool)
        if not all(type(v) in allowed or (type(v) in _SCALARS and isinstance(v, np.number)
                   and (complex_ok or not np.iscomplexobj(v))) for v in a.flat):
            raise ValueError('non-numeric entries')
    elif a.dtype.kind not in ('biufcUS' if complex_ok else 'biuf'):
        raise ValueError('non-numeric entries')
    a = np.asarray(a, dtype=complex if complex_ok else float)
    if not nonfinite and not np.isfinite(a).all():
        raise ValueError('non-finite entries')
    return a

def _guard(check):
    def is_solution(problem, solution) -> bool:
        try:
            if not _plain(solution):
                return False
            with np.errstate(all='ignore'):
                return bool(check(problem, solution))
        except Exception:
            return False
    return is_solution

from ortools.sat.python import cp_model

def _integer_array(value):
    raw = np.asarray(value)
    if raw.dtype.kind in 'iu':
        return raw
    obj = np.asarray(value, dtype=object)
    if not all((type(v) is int or (type(v) in _SCALARS and isinstance(v, np.integer)))
               and not isinstance(v, (bool, np.bool_)) for v in obj.flat):
        raise ValueError('integer entries required')
    return np.asarray(obj, dtype=np.int64)

@_guard
def is_solution(problem, solution) -> bool:
    tour = _integer_array(solution)
    n = len(problem)
    if tour.shape!=(n+1,) or tour.dtype.kind not in 'iu' or tour[0]!=0 or tour[-1]!=0:
        return False
    if not np.array_equal(np.sort(tour[:-1]), np.arange(n)):
        return False
    distances = [problem[int(i)][int(j)] for i,j in zip(tour[:-1],tour[1:])]
    if any(d<=0 for d in distances):
        return False
    cost = sum(distances)
    model = cp_model.CpModel()
    x = {(i,j):model.NewBoolVar(f'x_{i}_{j}') for i in range(n) for j in range(n) if i!=j}
    model.AddCircuit([(i,j,v) for (i,j),v in x.items()])
    model.Minimize(sum(problem[i][j]*v for (i,j),v in x.items()))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    status = solver.Solve(model)
    return status==cp_model.OPTIMAL and cost<=solver.ObjectiveValue()

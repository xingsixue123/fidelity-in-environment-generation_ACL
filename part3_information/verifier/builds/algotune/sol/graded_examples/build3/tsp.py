import numpy as np
from ortools.sat.python import cp_model
import functools
from numbers import Number

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

def array(x, shape=None, complex_ok=False):
    raw = np.asarray(x)
    if raw.dtype.kind == 'O' and all(isinstance(v, Number) for v in raw.flat):
        pass
    elif raw.dtype.kind not in 'biufc' and not (complex_ok and raw.dtype.kind in 'US'):
        raise ValueError("not numeric")
    a = np.asarray(x, dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if not np.all(np.isfinite(a)):
        raise ValueError("nonfinite")
    return a

def integers(x, shape=None):
    a = np.asarray(x)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if a.dtype.kind not in 'iu':
        raise ValueError("not integers")
    return a.astype(np.int64)

@safe
def is_solution(problem, solution):
    D = array(problem)
    n = len(D)
    route = integers(solution,(n+1,))
    if route[0]!=0 or route[-1]!=0 or sorted(route[:-1].tolist())!=list(range(n)):
        return False
    cost = int(sum(D[route[i],route[i+1]] for i in range(n)))
    model=cp_model.CpModel()
    x={(i,j):model.NewBoolVar(f'x{i}_{j}') for i in range(n) for j in range(n) if i!=j}
    model.AddCircuit([(i,j,v) for (i,j),v in x.items()])
    model.Add(sum(int(D[i,j])*v for (i,j),v in x.items()) <= cost-1)
    solver=cp_model.CpSolver()
    solver.parameters.num_search_workers=1
    return solver.Solve(model)==cp_model.INFEASIBLE

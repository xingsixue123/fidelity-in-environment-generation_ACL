import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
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

def number(x):
    a = array(x, ())
    return float(a)

@safe
def is_solution(problem, solution):
    fixed = array(problem['fixed_costs'])
    caps = array(problem['capacities'], fixed.shape)
    demands = array(problem['demands'])
    n, m = len(fixed), len(demands)
    costs = array(problem['transportation_costs'], (n,m))
    y = array(solution['facility_status'], (n,))
    x = array(solution['assignments'], (n,m))
    if (not np.allclose(y,np.round(y),rtol=0,atol=1e-7)
        or not np.allclose(x,np.round(x),rtol=0,atol=1e-7)
        or np.any((y < -1e-7)|(y > 1+1e-7))
        or np.any((x < -1e-7)|(x > 1+1e-7))):
        return False
    y = np.round(y); x = np.round(x)
    if (not np.array_equal(x.sum(axis=0),np.ones(m))
        or np.any(x > y[:,None])
        or np.any(x @ demands > caps*y + 1e-7)):
        return False
    value = fixed @ y + np.sum(costs*x)
    if abs(number(solution['objective_value'])-value) > 1e-6*max(1.,abs(value)):
        return False
    # One mixed integer program certifies that the feasible assignment is optimal.
    c = np.r_[fixed, costs.ravel()]
    C = lil_matrix((m+n, n+n*m))
    lo = np.full(m+n,-np.inf); hi = np.zeros(m+n)
    lo[:m] = hi[:m] = 1.
    for j in range(m):
        for i in range(n):
            C[j,n+i*m+j] = 1
    for i in range(n):
        C[m+i,i] = -caps[i]
        C[m+i,n+i*m:n+(i+1)*m] = demands
    opt = milp(c, integrality=np.ones(len(c)), bounds=Bounds(0,1),
               constraints=LinearConstraint(C.tocsr(),lo,hi),
               options={'mip_rel_gap':1e-8})
    return opt.success and value <= opt.fun + 1e-5*max(1.,abs(opt.fun))

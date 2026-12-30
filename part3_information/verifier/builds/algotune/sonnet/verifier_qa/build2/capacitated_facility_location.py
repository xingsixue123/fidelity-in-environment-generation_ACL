"""Validator for the capacitated_facility_location task (numpy + scipy/HiGHS)."""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _reference_optimum(f, cap, d, C):
    """Optimal objective of the CFLP MIP (HiGHS via scipy.optimize.milp); None if it cannot be solved."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy import sparse
    n, m = C.shape
    nv = n + n * m
    c = np.concatenate([f, C.reshape(-1)])
    ii = np.repeat(np.arange(n), m)
    jj = np.tile(np.arange(m), n)
    xcol = n + ii * m + jj
    # sum_i x_ij = 1
    A_assign = sparse.csr_matrix((np.ones(n * m), (jj, xcol)), shape=(m, nv))
    # sum_j d_j x_ij - s_i y_i <= 0
    rows = np.concatenate([ii, np.arange(n)])
    cols = np.concatenate([xcol, np.arange(n)])
    vals = np.concatenate([d[jj], -cap])
    A_cap = sparse.csr_matrix((vals, (rows, cols)), shape=(n, nv))
    # x_ij - y_i <= 0
    r2 = np.concatenate([np.arange(n * m), np.arange(n * m)])
    c2 = np.concatenate([xcol, ii])
    v2 = np.concatenate([np.ones(n * m), -np.ones(n * m)])
    A_link = sparse.csr_matrix((v2, (r2, c2)), shape=(n * m, nv))
    cons = [LinearConstraint(A_assign, np.ones(m), np.ones(m)),
            LinearConstraint(A_cap, -np.inf, np.zeros(n)),
            LinearConstraint(A_link, -np.inf, np.zeros(n * m))]
    res = milp(c, constraints=cons, integrality=np.ones(nv), bounds=Bounds(np.zeros(nv), np.ones(nv)))
    if res.status != 0 or res.x is None or res.fun is None or not np.isfinite(res.fun):
        return None
    return float(res.fun)


def _check(problem, solution):
    f = _real(problem['fixed_costs'])
    cap = _real(problem['capacities'])
    d = _real(problem['demands'])
    C = _real(problem['transportation_costs'])
    if f is None or cap is None or d is None or C is None:
        return False
    n, m = len(f), len(d)
    if f.ndim != 1 or cap.ndim != 1 or d.ndim != 1 or len(cap) != n or C.shape != (n, m) or n == 0 or m == 0:
        return False
    if not isinstance(solution, dict):
        return False
    if 'objective_value' not in solution or 'facility_status' not in solution or 'assignments' not in solution:
        return False  # objective_value must be present, its value is ignored
    fs = dict.get(solution, 'facility_status')
    asg = dict.get(solution, 'assignments')
    if not _seq(fs):
        return False
    fa = np.asarray(fs)
    if fa.ndim != 1 or len(fa) != n or fa.dtype.kind not in 'biuf':
        return False
    if fa.dtype.kind == 'f' and not np.all(np.isfinite(fa)):
        return False
    y = (fa != 0).astype(np.float64)  # cast to bool: any non-zero counts as open
    X = _real(asg)
    if X is None or X.shape != (n, m):
        return False
    X = np.round(X)
    if np.any((X != 0) & (X != 1)):
        return False
    # every customer assigned to exactly one facility
    if not np.all(X.sum(axis=0) == 1):
        return False
    # assignment only to open facilities
    if np.any(X > y[:, None]):
        return False
    # capacity
    load = X @ d
    if np.any(load > cap * y + 1e-7 + 1e-9 * np.abs(cap)):
        return False
    cost = float(f @ y + np.sum(C * X))
    ref = _reference_optimum(f, cap, d, C)
    if ref is None:
        return False
    return cost <= 1.01 * ref + 1e-6


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

"""Validator for the capacitated_facility_location task.

Accepted: {"objective_value": v, "facility_status": y, "assignments": x} with
  * y: n entries, each a bool or a number within 1e-6 of 0/1; x: n x m numbers within 1e-6 of 0/1,
  * every customer served by exactly one facility (sum_i x_ij = 1), only by open facilities (x_ij <= y_i),
  * capacities respected: sum_j d_j x_ij <= s_i y_i + 1e-6 max(1, s_i),
  * objective_value equals sum_i f_i y_i + sum_ij c_ij x_ij (computed from the rounded y, x) within
    1e-6 relative,
  * that objective is optimal up to the default relative MIP gap of HiGHS used by the reference:
        objective <= U * (1 + 1e-4) + 1e-9 |U|,
    where U is the incumbent of HiGHS (scipy.optimize.milp, same strong formulation as the reference, HiGHS's
    default 1e-4 relative gap, like the reference). Since U >= OPT, every solution within the solver gap of the
    optimum is accepted; the worst accepted value is about OPT * (1 + 2e-4).
"""
import numpy as np

INT_TOL = 1e-6
GAP = 1e-4


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _binary_array(x, shape):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        flat = a.ravel().tolist()
        if any(isinstance(v, (str, bytes)) or v is None for v in flat):
            return None
        a = np.array([float(v) for v in flat], dtype=np.float64).reshape(a.shape)
    if a.dtype.kind not in "biuf":
        return None
    a = a.astype(np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    r = np.round(a)
    if np.any(np.abs(a - r) > INT_TOL) or np.any((r != 0) & (r != 1)):
        return None
    return r


def _optimum(f, s, d, C):
    import scipy.sparse as sp
    from scipy.optimize import Bounds, LinearConstraint, milp
    n, m = C.shape
    N = n + n * m
    c = np.concatenate([f, C.ravel()])
    A1 = sp.hstack([sp.csr_matrix((m, n)), sp.hstack([sp.identity(m, format="csr")] * n)]).tocsr()
    A2 = sp.hstack([-sp.diags(s), sp.kron(sp.identity(n), sp.csr_matrix(d[None, :]))]).tocsr()
    A3 = sp.hstack([-sp.kron(sp.identity(n), sp.csr_matrix(np.ones((m, 1)))), sp.identity(n * m)]).tocsr()
    cons = [LinearConstraint(A1, 1, 1), LinearConstraint(A2, -np.inf, 0), LinearConstraint(A3, -np.inf, 0)]
    res = milp(c, constraints=cons, integrality=np.ones(N), bounds=Bounds(0, 1),
               options={"mip_rel_gap": GAP, "time_limit": 3600.0})
    if res.x is None or res.fun is None:
        return None
    return float(res.fun)


def _check(problem, solution):
    f = np.asarray(problem["fixed_costs"], dtype=np.float64)
    s = np.asarray(problem["capacities"], dtype=np.float64)
    d = np.asarray(problem["demands"], dtype=np.float64)
    C = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n = f.shape[0]
    m = d.shape[0]
    if C.shape != (n, m) or s.shape != (n,):
        return False
    if not isinstance(solution, dict):
        return False
    if not all(k in solution for k in ("objective_value", "facility_status", "assignments")):
        return False
    y = _binary_array(solution["facility_status"], (n,))
    x = _binary_array(solution["assignments"], (n, m))
    if y is None or x is None:
        return False
    try:
        claimed = float(solution["objective_value"])
    except Exception:
        return False
    if not np.isfinite(claimed):
        return False
    if np.any(x.sum(axis=0) != 1):
        return False
    if np.any(x > y[:, None]):
        return False
    load = x @ d
    if np.any(load > s * y + 1e-6 * np.maximum(1.0, s)):
        return False
    obj = float(f @ y + np.sum(C * x))
    if abs(claimed - obj) > 1e-6 * max(1.0, abs(obj)):
        return False
    upper = _optimum(f, s, d, C)
    if upper is None:
        return False
    return obj <= upper * (1.0 + GAP) + 1e-9 * abs(upper)

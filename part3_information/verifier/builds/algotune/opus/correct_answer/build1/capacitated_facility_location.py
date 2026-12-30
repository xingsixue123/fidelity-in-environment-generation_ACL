"""Validator for the capacitated_facility_location task.

Checks
  * facility_status: n booleans (0/1 numbers accepted); assignments: n x m matrix with 0/1 entries (1e-6 tol);
  * every customer assigned to exactly one facility, only to open facilities, capacities respected
    (sum_j d_j x_ij <= s_i y_i, relative tol 1e-9);
  * objective_value consistent with the objective recomputed from (y, x) (relative 1e-6);
  * optimality: the recomputed objective must be <= LB * (1 + 2e-4), where LB is the dual bound of an exact HiGHS
    MILP solve (mip_rel_gap 1e-6).  2e-4 covers the reference solver's own default MIP gap (1e-4), so any solution
    the reference itself might return is accepted; any optimal assignment is accepted.
"""
import numpy as np

BIN_TOL = 1e-6
OPT_RTOL = 2e-4


def _optimum_lower_bound(f, cap, dem, C):
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix
    n, m = C.shape
    nv = n + n * m
    c = np.concatenate([f, C.ravel()])
    ii, jj = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    xidx = (n + ii * m + jj).ravel()
    A1 = coo_matrix((np.ones(n * m), (jj.ravel(), xidx)), shape=(m, nv))
    A2 = coo_matrix((np.concatenate([np.tile(dem, n), -cap]),
                     (np.concatenate([ii.ravel(), np.arange(n)]), np.concatenate([xidx, np.arange(n)]))),
                    shape=(n, nv))
    A3 = coo_matrix((np.concatenate([np.ones(n * m), -np.ones(n * m)]),
                     (np.concatenate([np.arange(n * m), np.arange(n * m)]), np.concatenate([xidx, ii.ravel()]))),
                    shape=(n * m, nv))
    cons = [LinearConstraint(A1.tocsr(), 1, 1), LinearConstraint(A2.tocsr(), -np.inf, 0),
            LinearConstraint(A3.tocsr(), -np.inf, 0)]
    res = milp(c, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
               options={"mip_rel_gap": 1e-6})
    if res.status != 0 or res.x is None:
        return None
    lb = getattr(res, "mip_dual_bound", None)
    if lb is None or not np.isfinite(lb):
        lb = float(res.fun)
    return float(min(lb, res.fun))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    f = np.asarray(problem["fixed_costs"], dtype=np.float64)
    cap = np.asarray(problem["capacities"], dtype=np.float64)
    dem = np.asarray(problem["demands"], dtype=np.float64)
    C = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n, m = f.size, dem.size
    if C.shape != (n, m) or cap.shape != (n,):
        return False
    if not isinstance(solution, dict):
        return False
    for key in ("objective_value", "facility_status", "assignments"):
        if key not in solution:
            return False

    # facility_status
    fs = solution["facility_status"]
    if fs is None or isinstance(fs, (str, bytes, dict, set)):
        return False
    y = np.asarray(fs)
    if y.dtype == object:
        y = np.asarray(fs, dtype=np.float64)
    if y.shape != (n,) or y.dtype.kind not in "biuf":
        return False
    y = y.astype(np.float64)
    if not np.all(np.isfinite(y)) or not np.all((np.abs(y) <= BIN_TOL) | (np.abs(y - 1) <= BIN_TOL)):
        return False
    y = np.round(y)

    # assignments
    asg = solution["assignments"]
    if asg is None or isinstance(asg, (str, bytes, dict, set)):
        return False
    X = np.asarray(asg)
    if X.dtype == object:
        X = np.asarray(asg, dtype=np.float64)
    if X.shape != (n, m) or X.dtype.kind not in "biuf":
        return False
    X = X.astype(np.float64)
    if not np.all(np.isfinite(X)) or not np.all((np.abs(X) <= BIN_TOL) | (np.abs(X - 1) <= BIN_TOL)):
        return False
    X = np.round(X)

    # objective value
    ov = solution["objective_value"]
    if isinstance(ov, (bool, np.bool_, str, bytes)) or ov is None:
        return False
    ov = float(ov)
    if not np.isfinite(ov):
        return False

    # feasibility
    if not np.all(X.sum(axis=0) == 1.0):
        return False
    if np.any(X > y[:, None]):
        return False
    load = X @ dem
    if np.any(load > cap * y + 1e-9 * np.maximum(1.0, np.abs(cap))):
        return False

    obj = float(f @ y + np.sum(C * X))
    if abs(ov - obj) > 1e-6 * max(1.0, abs(obj)):
        return False

    lb = _optimum_lower_bound(f, cap, dem, C)
    if lb is None:
        return False
    return obj <= lb * (1.0 + OPT_RTOL) + 1e-9 * max(1.0, abs(lb))

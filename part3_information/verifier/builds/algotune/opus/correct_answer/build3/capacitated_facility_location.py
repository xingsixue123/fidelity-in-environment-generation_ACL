"""Validator for the capacitated_facility_location task.

Answer: {"objective_value": float, "facility_status": n booleans, "assignments": n x m}.
  * facility_status: booleans (or 0/1 numbers); assignments: entries within 1e-6 of 0
    or 1 (rounded before all checks, so the checked solution is exactly integral);
  * every customer assigned to exactly one facility; customers only assigned to open
    facilities; capacity: sum_j d_j x_ij <= s_i y_i (+1e-6 relative slack);
  * reported objective_value equals f.y + sum(c * x) of the submitted solution
    (relative 1e-6);
  * optimality: the MILP is solved here with HiGHS (scipy.optimize.milp, same model as
    the reference, default relative MIP gap 1e-4 like the reference solve).  With P the
    best objective HiGHS finds (opt <= P <= opt * (1 + 1e-4)), the answer is accepted
    iff its objective <= P * (1 + 1e-4), i.e. anything within the reference's own MIP
    gap tolerance of the optimum passes and clearly suboptimal answers fail.
"""
import numpy as np


def _build(f, s, d, C):
    from scipy.sparse import coo_matrix

    n = f.size
    m = d.size
    nv = n + n * m
    c = np.concatenate([f, C.ravel()])
    I, J = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    xi = n + (I * m + J).ravel()
    rows = [J.ravel(), m + I.ravel(), m + np.arange(n),
            m + n + (I * m + J).ravel(), m + n + (I * m + J).ravel()]
    cols = [xi, xi, np.arange(n), xi, I.ravel()]
    vals = [np.ones(n * m), np.tile(d, n), -s, np.ones(n * m), -np.ones(n * m)]
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                   shape=(m + n + n * m, nv)).tocsc()
    lo = np.concatenate([np.ones(m), np.full(n + n * m, -np.inf)])
    hi = np.concatenate([np.ones(m), np.zeros(n + n * m)])
    return c, A, lo, hi


def _best_objective(f, s, d, C):
    from scipy.optimize import Bounds, LinearConstraint, milp

    c, A, lo, hi = _build(f, s, d, C)
    res = milp(c, constraints=LinearConstraint(A, lo, hi),
               integrality=np.ones(c.size), bounds=Bounds(0, 1),
               options={"time_limit": 3600.0})
    if res.x is None or res.fun is None:
        return None
    return float(res.fun)


def _scalar(v):
    """A real number (Python/numpy scalar or 0-d/size-1 numeric array); None otherwise."""
    if v is None or isinstance(v, (bool, np.bool_, str, bytes)):
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    a = np.asarray(v)
    if a.dtype.kind not in "iuf" or a.size != 1:
        return None
    return float(a.reshape(()))


def _check(problem, solution):
    f = np.asarray(problem["fixed_costs"], dtype=np.float64).ravel()
    s = np.asarray(problem["capacities"], dtype=np.float64).ravel()
    d = np.asarray(problem["demands"], dtype=np.float64).ravel()
    C = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n, m = f.size, d.size
    if s.size != n or C.shape != (n, m):
        return False
    if not isinstance(solution, dict):
        return False
    if not all(key in solution for key in ("objective_value", "facility_status", "assignments")):
        return False

    fs = solution["facility_status"]
    if fs is None or isinstance(fs, (str, bytes, dict, set)):
        return False
    fs0 = np.asarray(fs)
    if fs0.shape != (n,):
        return False
    if fs0.dtype.kind == "b":
        y = fs0.astype(np.float64)
    elif fs0.dtype.kind in "iuf":
        y = fs0.astype(np.float64)
        if not np.all((y == 0) | (y == 1)):
            return False
    else:
        return False

    asg = solution["assignments"]
    if asg is None or isinstance(asg, (str, bytes, dict, set)):
        return False
    a0 = np.asarray(asg)
    if a0.dtype.kind not in "biuf" or a0.shape != (n, m):
        return False
    X = a0.astype(np.float64)
    if not np.all(np.isfinite(X)):
        return False
    Xr = np.rint(X)
    if np.max(np.abs(X - Xr), initial=0.0) > 1e-6 or not np.all((Xr == 0) | (Xr == 1)):
        return False
    X = Xr

    rep = _scalar(solution["objective_value"])
    if rep is None or not np.isfinite(rep):
        return False

    # feasibility
    if not np.all(X.sum(axis=0) == 1):
        return False
    if np.any(X > y[:, None]):
        return False
    load = X @ d
    if np.any(load > s * y + 1e-6 * np.maximum(1.0, np.abs(s))):
        return False

    obj = float(f @ y + np.sum(C * X))
    if abs(rep - obj) > 1e-6 * max(1.0, abs(obj)):
        return False

    best = _best_objective(f, s, d, C)
    if best is None:
        return False
    return obj <= best * (1.0 + 1e-4) + 1e-9 * max(1.0, abs(best))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

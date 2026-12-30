"""Validator for capacitated_facility_location.

A solution is accepted iff it is a feasible binary CFLP solution (every customer served by exactly one open
facility, capacities respected), its reported objective equals its true cost, and that cost is not worse than
the optimum found by the reference MIP (HiGHS via cvxpy).
"""
import logging
import math

import numpy as np

_BIN_TOL = 1e-6        # tolerance for 0/1 values
_CAP_TOL = 1e-6        # relative tolerance on capacity constraints
_OBJ_RTOL = 1e-6       # reported objective vs recomputed cost; cost vs reference optimum


def _num_array(x, ndim):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "biuf":
        return None
    a = a.astype(np.float64)
    if a.ndim != ndim or not np.all(np.isfinite(a)):
        return None
    return a


def _reference_objective(fixed_costs, capacities, demands, costs):
    """Same model as the task's reference solve(); returns optimal objective (inf if infeasible/failure)."""
    import cvxpy as cp
    n, m = costs.shape
    y = cp.Variable(n, boolean=True)
    x = cp.Variable((n, m), boolean=True)
    objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(costs, x)))
    constraints = [cp.sum(x, axis=0) == 1]
    for i in range(n):
        constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
        constraints.append(x[i, :] <= y[i])
    prob = cp.Problem(objective, constraints)
    try:
        prob.solve(solver=cp.HIGHS, verbose=False)
    except Exception:
        return None
    if prob.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
        if prob.status in (cp.INFEASIBLE, cp.INFEASIBLE_INACCURATE):
            return math.inf
        return None
    yv = np.clip(np.round(y.value), 0, 1)
    xv = np.clip(np.round(x.value), 0, 1)
    return float(fixed_costs @ yv + np.sum(costs * xv))


def _check(problem, solution):
    fixed_costs = np.asarray(problem["fixed_costs"], dtype=np.float64)
    capacities = np.asarray(problem["capacities"], dtype=np.float64)
    demands = np.asarray(problem["demands"], dtype=np.float64)
    costs = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n, m = fixed_costs.size, demands.size
    if costs.shape != (n, m):
        return False

    if not isinstance(solution, dict):
        return False
    for key in ("objective_value", "facility_status", "assignments"):
        if key not in solution:
            return False

    # objective value: a real number
    obj = solution["objective_value"]
    if isinstance(obj, (bool, np.bool_, str, bytes)) or obj is None:
        return False
    obj = np.asarray(obj)
    if obj.dtype == object or obj.dtype.kind not in "iuf" or obj.size != 1:
        return False
    obj = float(obj.reshape(-1)[0])
    if math.isnan(obj):
        return False
    if math.isinf(obj):
        # "no feasible solution" answer: only correct if the instance really is infeasible
        if obj < 0:
            return False
        ref = _reference_objective(fixed_costs, capacities, demands, costs)
        return ref is not None and math.isinf(ref)

    # facility status: n booleans (bool / 0 / 1)
    status = solution["facility_status"]
    if isinstance(status, (str, bytes, dict)) or status is None:
        return False
    if isinstance(status, np.ndarray):
        status = status.tolist() if status.ndim == 1 else None
    elif not isinstance(status, (list, tuple)):
        status = None
    if status is None:
        return False
    if len(status) != n:
        return False
    y = np.zeros(n)
    for i, s in enumerate(status):
        if isinstance(s, (bool, np.bool_)):
            y[i] = 1.0 if s else 0.0
        elif isinstance(s, (int, float, np.integer, np.floating)) and float(s) in (0.0, 1.0):
            y[i] = float(s)
        else:
            return False

    x = _num_array(solution["assignments"], 2)
    if x is None or x.shape != (n, m):
        return False
    if np.any(np.abs(x - np.round(x)) > _BIN_TOL) or np.any(x < -_BIN_TOL) or np.any(x > 1 + _BIN_TOL):
        return False
    x = np.round(x)

    # each customer served exactly once, only by open facilities, capacities respected
    if not np.all(x.sum(axis=0) == 1):
        return False
    if np.any(x > y[:, None]):
        return False
    load = x @ demands
    if np.any(load > capacities * y + _CAP_TOL * np.maximum(1.0, capacities)):
        return False

    true_cost = float(fixed_costs @ y + np.sum(costs * x))
    if not abs(obj - true_cost) <= _OBJ_RTOL * max(1.0, abs(true_cost)):
        return False

    ref = _reference_objective(fixed_costs, capacities, demands, costs)
    if ref is None:
        # reference solver failed: fall back to feasibility only (cannot certify optimality otherwise)
        logging.warning("cflp validator: reference solve failed")
        return False
    if math.isinf(ref):
        # reference claims infeasible but we have a feasible solution: accept the feasible one
        return True
    return true_cost <= ref + _OBJ_RTOL * max(1.0, abs(ref))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

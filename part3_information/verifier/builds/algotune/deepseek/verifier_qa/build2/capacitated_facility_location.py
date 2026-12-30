"""Validator for the capacitated facility location task."""
import numpy as np
import cvxpy as cp


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def _reference(problem):
    fixed_costs = np.asarray(problem['fixed_costs'], dtype=float)
    capacities = np.asarray(problem['capacities'], dtype=float)
    demands = np.asarray(problem['demands'], dtype=float)
    transport = np.asarray(problem['transportation_costs'], dtype=float)
    n_fac = fixed_costs.size
    n_cus = demands.size
    y = cp.Variable(n_fac, boolean=True)
    x = cp.Variable((n_fac, n_cus), boolean=True)
    objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(transport, x)))
    constraints = []
    for j in range(n_cus):
        constraints.append(cp.sum(x[:, j]) == 1)
    for i in range(n_fac):
        constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
        for j in range(n_cus):
            constraints.append(x[i, j] <= y[i])
    pb = cp.Problem(objective, constraints)
    try:
        pb.solve(solver=cp.HIGHS, verbose=False)
    except Exception:
        return None
    if pb.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
        return None
    try:
        value = float(pb.value)
    except Exception:
        return None
    if not np.isfinite(value):
        return None
    return value


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        fixed = np.asarray(problem['fixed_costs'], dtype=float)
        capacities = np.asarray(problem['capacities'], dtype=float)
        demands = np.asarray(problem['demands'], dtype=float)
        transport = np.asarray(problem['transportation_costs'], dtype=float)
        n_fac = fixed.size
        n_cus = demands.size
        if n_fac == 0 or n_cus == 0:
            return False
        if transport.shape != (n_fac, n_cus) or capacities.shape != (n_fac,):
            return False
        if not (np.all(np.isfinite(fixed)) and np.all(np.isfinite(capacities))
                and np.all(np.isfinite(demands)) and np.all(np.isfinite(transport))):
            return False
        if not isinstance(solution, dict):
            return False
        # objective_value must be present, but its numeric content is ignored.
        if 'objective_value' not in solution:
            return False
        if 'facility_status' not in solution or 'assignments' not in solution:
            return False
        status_raw = solution['facility_status']
        assign_raw = solution['assignments']
        if not _is_seq(status_raw) or not _is_seq(assign_raw):
            return False
        if len(status_raw) != n_fac:
            return False
        status = np.zeros(n_fac, dtype=bool)
        for i, v in enumerate(list(status_raw)):
            if isinstance(v, (bool, np.bool_)):
                status[i] = bool(v)
            elif isinstance(v, (int, float, np.integer, np.floating)):
                if not np.isfinite(float(v)):
                    return False
                status[i] = bool(v)
            else:
                return False
        try:
            assign = _numeric_array(assign_raw)
        except Exception:
            return False
        if assign is None or assign.ndim != 2 or assign.shape != (n_fac, n_cus):
            return False
        if not np.all(np.isfinite(assign)):
            return False
        x = np.clip(np.round(assign), 0.0, 1.0)

        # Feasibility of the rounded binary assignment.
        if np.max(np.abs(x.sum(axis=0) - 1.0)) > 1e-9:
            return False
        for i in range(n_fac):
            if np.any(x[i, :] > 0.0) and not status[i]:
                return False
            served = float(np.dot(demands, x[i, :]))
            cap = float(capacities[i]) if status[i] else 0.0
            if served > cap + 1e-7 * max(1.0, abs(cap)):
                return False

        recomputed = float(np.dot(fixed, status.astype(float))
                           + np.sum(transport * x))
        ref = _reference(problem)
        if ref is None:
            return False
        return recomputed <= 1.01 * ref + 1e-6
    except Exception:
        return False

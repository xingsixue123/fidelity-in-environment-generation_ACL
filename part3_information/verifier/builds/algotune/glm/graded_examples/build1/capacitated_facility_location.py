import numpy as np


def _array(value, shape=None, finite=True):
    try:
        out = np.asarray(value, dtype=float)
    except Exception:
        return None
    if shape is not None and out.shape != shape:
        return None
    if finite and not np.all(np.isfinite(out)):
        return None
    return out


def is_solution(problem, solution) -> bool:
    try:
        fixed = _array(problem.get("fixed_costs"))
        capacities = _array(problem.get("capacities"))
        demands = _array(problem.get("demands"))
        costs = _array(problem.get("transportation_costs"))
        if fixed is None or capacities is None or demands is None or costs is None:
            return False
        n_facilities, n_customers = costs.shape
        if fixed.shape != (n_facilities,) or capacities.shape != (n_facilities,) or demands.shape != (n_customers,):
            return False
        if np.any(fixed < 0) or np.any(capacities <= 0) or np.any(demands < 0) or np.any(costs < 0):
            return False
        status = solution.get("facility_status")
        assignments = solution.get("assignments")
        claimed = solution.get("objective_value")
        if not isinstance(status, (list, tuple)) or len(status) != n_facilities:
            return False
        opened = np.asarray([bool(v) for v in status], dtype=bool)
        x = _array(assignments, (n_facilities, n_customers))
        if x is None or np.any(x < -1e-7) or np.any(x > 1 + 1e-7):
            return False
        x = np.clip(x, 0, 1)
        x[~opened, :] = 0.0
        if np.max(np.abs(np.sum(x, axis=0) - 1)) > 1e-6:
            return False
        if np.max(demands @ x.T - capacities * opened.astype(float)) > 1e-6 * max(1, np.max(demands)):
            return False
        objective = float(np.dot(fixed, opened.astype(float)) + np.sum(costs * x))
        if claimed is None or not np.isfinite(float(claimed)) or abs(objective - float(claimed)) > 1e-6 * max(1, abs(objective)):
            return False

        return True
    except Exception:
        return False

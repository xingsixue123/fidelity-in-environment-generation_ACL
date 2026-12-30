import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def _finite(value):
    try:
        array = np.asarray(value, dtype=float)
    except Exception:
        return False
    return array.size == 1 and bool(np.isfinite(array).all())


def is_solution(problem, solution) -> bool:
    try:
        fixed_costs = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        status = solution["facility_status"]
        assignments = solution["assignments"]
        objective = solution["objective_value"]
    except Exception:
        return False

    try:
        if not (_finite(objective) and fixed_costs.ndim == 1 and capacities.ndim == 1):
            return False
        n = fixed_costs.size
        m = demands.size
        if costs.shape != (n, m) or capacities.size != n:
            return False
        if not (np.isfinite(fixed_costs).all() and np.isfinite(capacities).all()):
            return False
        if not (np.isfinite(demands).all() and np.isfinite(costs).all()):
            return False

        facility = np.asarray(status, dtype=float)
        x = np.asarray(assignments, dtype=float)
        if facility.shape != (n,) or x.shape != (n, m):
            return False
        if not (np.isfinite(facility).all() and np.isfinite(x).all()):
            return False
        if np.any(np.abs(facility - np.round(facility)) > 1e-8):
            return False
        if np.any(np.abs(x - np.round(x)) > 1e-8):
            return False
        facility = np.round(facility).astype(int)
        x = np.round(x).astype(int)
        if not np.all(np.isin(facility, [0, 1])) or not np.all(np.isin(x, [0, 1])):
            return False
        if not np.array_equal(x, x * facility[:, None]):
            return False
        if np.any(x.sum(axis=0) != 1):
            return False
        if np.any(demands @ x.T > capacities * facility + 1e-7 * (1.0 + capacities)):
            return False

        num_vars = n + n * m
        ii, jj = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
        rows = np.concatenate((np.tile(np.arange(m), n), np.repeat(m + np.arange(n), m + 1), np.repeat(m + n + ii.ravel(), 2)))
        capacity_grid = np.empty((n, m + 1), dtype=int)
        capacity_grid[:, 0] = np.arange(n)
        capacity_grid[:, 1:] = n + ii * m + jj
        capacity_columns = capacity_grid.ravel()
        cols = np.concatenate((n + ii.ravel() * m + jj.ravel(), capacity_columns, np.stack((np.repeat(np.arange(n), m), n + ii.ravel() * m + jj.ravel()), axis=1).ravel()))
        values = np.concatenate((np.ones(n * m), np.concatenate((-capacities, np.tile(demands, n))), np.stack((-np.ones(n * m), np.ones(n * m)), axis=1).ravel()))
        matrix = coo_matrix((values, (rows, cols)), shape=(m + n + n * m, num_vars)).tocsr()
        lower = np.full(m + n + n * m, -np.inf)
        upper = np.full(m + n + n * m, np.inf)
        lower[:m] = 1.0
        upper[:m] = 1.0
        upper[m:] = 0.0
        result = milp(
            np.concatenate((fixed_costs, costs.ravel())),
            constraints=LinearConstraint(matrix, lower, upper),
            integrality=np.ones(num_vars, dtype=int),
            bounds=Bounds(0.0, 1.0),
        )
        if not result.success or not np.isfinite(result.fun):
            return False
        actual_objective = float(fixed_costs @ facility + np.sum(costs * x))
        claimed_objective = float(objective)
        tolerance = 1e-6 * (1.0 + abs(result.fun))
        return (
            actual_objective <= result.fun + tolerance
            and abs(actual_objective - claimed_objective) <= tolerance
        )
    except Exception:
        return False

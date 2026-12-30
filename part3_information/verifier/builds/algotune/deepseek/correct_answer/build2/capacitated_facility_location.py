import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix


def _optimal_objective(fixed_costs, capacities, demands, transportation_costs):
    n = fixed_costs.size
    m = demands.size
    num_vars = n + n * m
    if num_vars == 0:
        return 0.0

    c = np.empty(num_vars, dtype=float)
    c[:n] = fixed_costs
    if n * m:
        c[n:] = transportation_costs.ravel()

    integrality = np.ones(num_vars, dtype=int)
    bounds = Bounds(lb=0.0, ub=1.0)
    num_constraints = m + n + n * m
    rows = []
    cols = []
    vals = []
    lower = np.full(num_constraints, -np.inf)
    upper = np.full(num_constraints, np.inf)

    for j in range(m):
        for i in range(n):
            rows.append(j)
            cols.append(n + i * m + j)
            vals.append(1.0)
        lower[j] = 1.0
        upper[j] = 1.0

    for i in range(n):
        row = m + i
        rows.append(row)
        cols.append(i)
        vals.append(-capacities[i])
        for j in range(m):
            rows.append(row)
            cols.append(n + i * m + j)
            vals.append(demands[j])
        upper[row] = 0.0

    for i in range(n):
        for j in range(m):
            row = m + n + i * m + j
            rows.append(row)
            cols.append(i)
            vals.append(-1.0)
            rows.append(row)
            cols.append(n + i * m + j)
            vals.append(1.0)
            upper[row] = 0.0

    matrix = csc_matrix((vals, (rows, cols)), shape=(num_constraints, num_vars))
    result = milp(
        c,
        constraints=LinearConstraint(matrix, lower, upper),
        integrality=integrality,
        bounds=bounds,
    )
    if not result.success or result.fun is None:
        return None
    return float(result.fun)


def is_solution(problem, solution) -> bool:
    try:
        fixed_costs = np.asarray(problem["fixed_costs"], dtype=float).reshape(-1)
        capacities = np.asarray(problem["capacities"], dtype=float).reshape(-1)
        demands = np.asarray(problem["demands"], dtype=float).reshape(-1)
        transportation = np.asarray(problem["transportation_costs"], dtype=float)
        n = fixed_costs.size
        m = demands.size
        if capacities.size != n or transportation.shape != (n, m):
            return False
        if not (
            np.all(np.isfinite(fixed_costs))
            and np.all(np.isfinite(capacities))
            and np.all(np.isfinite(demands))
            and np.all(np.isfinite(transportation))
        ):
            return False

        status = np.asarray(solution["facility_status"], dtype=float).reshape(-1)
        assignments = np.asarray(solution["assignments"], dtype=float)
        objective_value = float(solution["objective_value"])
        if status.size != n or assignments.shape != (n, m) or not np.isfinite(objective_value):
            return False
        if not (np.all(np.isfinite(status)) and np.all(np.isfinite(assignments))):
            return False
        if np.any(np.abs(status - np.rint(status)) > 1e-6) or np.any(status < -1e-6) or np.any(status > 1.0 + 1e-6):
            return False
        if np.any(np.abs(assignments - np.rint(assignments)) > 1e-6):
            return False
        if np.any(assignments < -1e-6) or np.any(assignments > 1.0 + 1e-6):
            return False

        y = np.clip(np.rint(status), 0.0, 1.0)
        x = np.clip(np.rint(assignments), 0.0, 1.0)
        scale = max(
            1.0,
            float(np.sum(np.abs(fixed_costs))),
            float(np.sum(np.abs(transportation))),
            float(np.sum(np.abs(demands))),
        )
        tolerance = 1e-6 * scale

        if not np.allclose(x.sum(axis=0), 1.0, rtol=0.0, atol=1e-6):
            return False
        if np.any(x > y[:, None] + 1e-6):
            return False
        used_capacity = demands.reshape(1, -1) @ x.T
        used_capacity = used_capacity.reshape(-1)
        if np.any(used_capacity > capacities * y + tolerance):
            return False

        value = float(fixed_costs @ y + np.sum(transportation * x))
        objective_scale = max(1.0, abs(value), abs(objective_value))
        if abs(value - objective_value) > 1e-5 * objective_scale:
            return False

        optimum = _optimal_objective(fixed_costs, capacities, demands, transportation)
        if optimum is None:
            return False
        if value > optimum + 1e-5 * max(1.0, abs(optimum)):
            return False
        return True
    except Exception:
        return False

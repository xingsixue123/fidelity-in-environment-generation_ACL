import cvxpy as cp
import numpy as np


def _reference_objective(fixed_costs, capacities, demands, transport):
    n_facilities = fixed_costs.size
    n_customers = demands.size
    y = cp.Variable(n_facilities, boolean=True)
    x = cp.Variable((n_facilities, n_customers), boolean=True)
    objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(transport, x)))
    constraints = []
    for j in range(n_customers):
        constraints.append(cp.sum(x[:, j]) == 1)
    for i in range(n_facilities):
        constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
        for j in range(n_customers):
            constraints.append(x[i, j] <= y[i])
    problem = cp.Problem(objective, constraints)
    try:
        problem.solve(solver=cp.HIGHS, verbose=False)
    except Exception:
        return None
    if problem.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
        return None
    try:
        value = float(problem.value)
    except Exception:
        return None
    if not np.isfinite(value):
        return None
    return value


def is_solution(problem, solution) -> bool:
    try:
        fixed_costs = np.asarray(problem['fixed_costs'], dtype=float)
        capacities = np.asarray(problem['capacities'], dtype=float)
        demands = np.asarray(problem['demands'], dtype=float)
        transport = np.asarray(problem['transportation_costs'], dtype=float)
        if fixed_costs.ndim != 1 or capacities.ndim != 1 or demands.ndim != 1:
            return False
        n_facilities = fixed_costs.size
        n_customers = demands.size
        if capacities.size != n_facilities or transport.shape != (n_facilities, n_customers):
            return False
        if not (np.all(np.isfinite(fixed_costs)) and np.all(np.isfinite(capacities))
                and np.all(np.isfinite(demands)) and np.all(np.isfinite(transport))):
            return False

        if not isinstance(solution, dict):
            return False
        if any(key not in solution for key in ('objective_value', 'facility_status', 'assignments')):
            return False
        # objective_value must be present, but it is otherwise ignored.

        status = solution['facility_status']
        if not isinstance(status, (list, tuple, np.ndarray)) or len(status) != n_facilities:
            return False
        try:
            open_flags = np.asarray([bool(v) for v in status], dtype=bool)
        except Exception:
            return False

        assignments = np.asarray(solution['assignments'], dtype=float)
        if assignments.shape != (n_facilities, n_customers):
            return False
        if not np.all(np.isfinite(assignments)):
            return False
        x = np.clip(np.round(assignments), 0.0, 1.0).astype(int)

        # Each customer exactly once.
        if np.any(np.sum(x, axis=0) != 1):
            return False
        # Capacity and linking constraints.
        for i in range(n_facilities):
            load = float(demands @ x[i, :])
            if load > capacities[i] * (1.0 if open_flags[i] else 0.0) + 1e-6:
                return False
            if not open_flags[i] and np.any(x[i, :] != 0):
                return False

        cost = float(fixed_costs @ open_flags.astype(float) + np.sum(transport * x))

        ref = _reference_objective(fixed_costs, capacities, demands, transport)
        if ref is None:
            return False
        return cost <= 1.01 * ref + 1e-6
    except Exception:
        return False

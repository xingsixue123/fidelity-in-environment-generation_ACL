"""Validator for the capacitated facility location task."""
import numpy as np
import cvxpy as cp


def _reference_objective(fixed_costs, capacities, demands, transportation_costs):
    n_facilities = fixed_costs.size
    n_customers = demands.size
    y = cp.Variable(n_facilities, boolean=True)
    x = cp.Variable((n_facilities, n_customers), boolean=True)
    objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(transportation_costs, x)))
    constraints = []
    for j in range(n_customers):
        constraints.append(cp.sum(x[:, j]) == 1)
    for i in range(n_facilities):
        constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
        for j in range(n_customers):
            constraints.append(x[i, j] <= y[i])
    prob = cp.Problem(objective, constraints)
    prob.solve(solver=cp.HIGHS, verbose=False)
    if prob.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        fixed_costs = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transportation_costs = np.asarray(problem["transportation_costs"], dtype=float)
        if fixed_costs.ndim != 1 or capacities.shape != fixed_costs.shape or demands.ndim != 1:
            return False
        n_facilities = fixed_costs.size
        n_customers = demands.size
        if transportation_costs.shape != (n_facilities, n_customers):
            return False
        if not isinstance(solution, dict):
            return False
        status = np.asarray(solution.get("facility_status"), dtype=float)
        assignments = np.asarray(solution.get("assignments"), dtype=float)
        objective_value = float(solution.get("objective_value"))
        if status.shape != (n_facilities,) or assignments.shape != (n_facilities, n_customers):
            return False
        if not (np.all(np.isfinite(status)) and np.all(np.isfinite(assignments))):
            return False
        if not np.isfinite(objective_value):
            return False

        # Binary variables (tolerate values already rounded to 0/1).
        if np.max(np.minimum(np.abs(status), np.abs(status - 1.0))) > 1e-6:
            return False
        if np.max(np.minimum(np.abs(assignments), np.abs(assignments - 1.0))) > 1e-6:
            return False
        y = status > 0.5
        x = assignments > 0.5

        # Feasibility.
        if np.any(np.sum(x, axis=0) != 1):
            return False
        if np.any(x & ~y[:, None]):
            return False
        loads = demands @ x.T
        if np.any(loads > capacities * y + 1e-9 * max(1.0, float(np.max(np.abs(capacities))))):
            return False

        computed = float(fixed_costs @ y.astype(float) + np.sum(transportation_costs * x))
        if abs(computed - objective_value) > 1e-6 * max(1.0, abs(computed)):
            return False

        ref_obj = _reference_objective(fixed_costs, capacities, demands, transportation_costs)
        if ref_obj is None:
            return False
        if computed > ref_obj + 1e-6 * max(1.0, abs(ref_obj)):
            return False
        return True
    except Exception:
        return False

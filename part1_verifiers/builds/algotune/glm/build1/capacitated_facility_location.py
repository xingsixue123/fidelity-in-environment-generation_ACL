import cvxpy as cp
import numpy as np

from _validator_utils import finite_array, norm_based_atol, numeric_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("objective_value", "facility_status", "assignments")):
            return False
        fixed_costs = finite_array(problem["fixed_costs"])
        capacities = finite_array(problem["capacities"])
        demands = finite_array(problem["demands"])
        costs = finite_array(problem["transportation_costs"])
        if fixed_costs is None or capacities is None or demands is None or costs is None:
            return False
        n_facilities = fixed_costs.size
        n_customers = demands.size
        if costs.shape != (n_facilities, n_customers) or capacities.size != n_facilities:
            return False
        status = numeric_array(solution["facility_status"], dtype=bool)
        assignments = numeric_array(solution["assignments"])
        objective_value = numeric_array(solution["objective_value"])
        if status is None or assignments is None or objective_value is None:
            return False
        if status.shape != (n_facilities,) or assignments.shape != (n_facilities, n_customers):
            return False
        if not np.isfinite(objective_value) or not np.all(np.isfinite(assignments)):
            return False
        if not np.all(np.isin(assignments, (0, 1))):
            return False
        assignments = assignments.astype(float)
        binary_status = np.isin(status.astype(float), (0, 1))
        if not np.all(binary_status):
            return False
        status = status.astype(bool)
        if not np.all(assignments <= status[:, None] + 1e-9):
            return False
        if not np.allclose(assignments.sum(axis=0), 1.0, atol=1e-7, rtol=1e-7):
            return False
        loads = assignments @ demands
        if np.any(loads > capacities + 1e-6 * np.maximum(1.0, np.abs(capacities))):
            return False
        computed_objective = float(fixed_costs @ status + np.sum(costs * assignments))
        if not np.isfinite(computed_objective):
            return False
        atol = norm_based_atol(costs)
        if abs(float(objective_value) - computed_objective) > atol:
            return False
        y = cp.Variable(n_facilities, boolean=True)
        x = cp.Variable((n_facilities, n_customers), boolean=True)
        objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(costs, x)))
        constraints = [cp.sum(x, axis=0) == 1, cp.sum(cp.multiply(demands[None, :], x), axis=1) <= cp.multiply(capacities, y), x <= cp.reshape(y, (n_facilities, 1))]
        reference_problem = cp.Problem(objective, constraints)
        reference_problem.solve(solver=cp.HIGHS, verbose=False)
        if reference_problem.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or reference_problem.value is None:
            return False
        return computed_objective <= float(reference_problem.value) + atol
    except Exception:
        return False


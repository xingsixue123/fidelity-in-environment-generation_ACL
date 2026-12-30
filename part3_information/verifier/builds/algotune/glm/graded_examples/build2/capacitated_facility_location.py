import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        if not {"objective_value", "facility_status", "assignments"}.issubset(solution):
            return False

        fixed_costs = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        n_facilities = fixed_costs.size
        n_customers = demands.size
        if costs.shape != (n_facilities, n_customers):
            return False
        if not all(np.all(np.isfinite(x)) for x in (fixed_costs, capacities, demands, costs)):
            return False
        if np.any(fixed_costs < 0) or np.any(capacities <= 0) or np.any(demands < 0) or np.any(costs < 0):
            return False

        status_values = np.asarray(solution["facility_status"])
        assignment_values = np.asarray(solution["assignments"], dtype=float)
        claimed_objective = float(solution["objective_value"])
        if status_values.shape != (n_facilities,) or assignment_values.shape != (n_facilities, n_customers):
            return False
        if not np.isfinite(claimed_objective) or not np.all(np.isfinite(assignment_values)):
            return False
        if np.any(np.abs(status_values - np.round(status_values)) > 1e-7):
            return False
        if np.any(np.abs(assignment_values - np.round(assignment_values)) > 1e-7):
            return False
        y = np.rint(status_values).astype(int)
        x = np.rint(assignment_values).astype(int)
        if np.any((y != 0) & (y != 1)) or np.any((x != 0) & (x != 1)):
            return False
        if np.any(x > y[:, None]):
            return False
        if not np.allclose(x.sum(axis=0), np.ones(n_customers), rtol=1e-7, atol=1e-7):
            return False
        loads = x @ demands
        if np.any(loads > capacities * y + 1e-7):
            return False

        computed_objective = float(fixed_costs @ y + np.sum(costs * x))
        if not np.isclose(claimed_objective, computed_objective, rtol=1e-6, atol=1e-5):
            return False

        facility = cp.Variable(n_facilities, boolean=True)
        assignment = cp.Variable((n_facilities, n_customers), boolean=True)
        objective = cp.Minimize(fixed_costs @ facility + cp.sum(cp.multiply(costs, assignment)))
        constraints = []
        for customer in range(n_customers):
            constraints.append(cp.sum(assignment[:, customer]) == 1)
        for facility_index in range(n_facilities):
            constraints.append(demands @ assignment[facility_index, :] <= capacities[facility_index] * facility[facility_index])
            constraints.append(assignment[facility_index, :] <= facility[facility_index])
        optimal_problem = cp.Problem(objective, constraints)
        optimal_problem.solve(solver=cp.HIGHS, verbose=False)
        if optimal_problem.status not in ("optimal", "optimal_inaccurate") or optimal_problem.value is None:
            return False
        best_objective = float(optimal_problem.value)
        tolerance = 1e-6 + 1e-8 * max(1.0, abs(best_objective))
        return computed_objective <= best_objective + tolerance
    except Exception:
        return False

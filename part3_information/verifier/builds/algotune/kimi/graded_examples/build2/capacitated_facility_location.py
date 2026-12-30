import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        status = np.asarray(solution["facility_status"], dtype=float)
        assignments = np.asarray(solution["assignments"], dtype=float)
        objective = float(solution["objective_value"])
        facilities, customers = len(fixed), len(demands)
        if capacities.shape != (facilities,) or transport.shape != (facilities, customers):
            return False
        if status.shape != (facilities,) or assignments.shape != (facilities, customers) or not np.isfinite(objective):
            return False
        if not all(np.all(np.isfinite(value)) for value in (fixed, capacities, demands, transport, status, assignments)):
            return False
        if np.any(np.minimum(np.abs(status), np.abs(status - 1.0)) > 1e-6):
            return False
        if np.any(np.minimum(np.abs(assignments), np.abs(assignments - 1.0)) > 1e-6):
            return False
        if not np.allclose(np.sum(assignments, axis=0), 1.0, rtol=1e-6, atol=1e-6):
            return False
        if np.any(assignments > status[:, None] + 1e-6):
            return False
        loads = assignments @ demands
        if np.any(loads > capacities * status + 1e-5):
            return False
        actual = float(fixed @ status + np.sum(transport * assignments))
        if not np.isclose(objective, actual, rtol=2e-6, atol=2e-5):
            return False
        open_variables = cp.Variable(facilities, boolean=True)
        assignment_variables = cp.Variable((facilities, customers), boolean=True)
        constraints = [cp.sum(assignment_variables[:, customer]) == 1 for customer in range(customers)]
        for facility in range(facilities):
            constraints.append(demands @ assignment_variables[facility, :] <= capacities[facility] * open_variables[facility])
            constraints.extend(assignment_variables[facility, customer] <= open_variables[facility] for customer in range(customers))
        model = cp.Problem(cp.Minimize(fixed @ open_variables + cp.sum(cp.multiply(transport, assignment_variables))), constraints)
        model.solve(solver=cp.HIGHS, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        return bool(actual <= float(model.value) + 2e-6 * max(1.0, abs(float(model.value))))
    except BaseException:
        return False

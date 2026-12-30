import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        facilities, customers = transport.shape
        if fixed.shape != (facilities,) or capacities.shape != (facilities,) or demands.shape != (customers,):
            return False
        status = np.asarray(solution["facility_status"], dtype=float)
        assignments = np.asarray(solution["assignments"], dtype=float)
        objective_value = float(solution["objective_value"])
        if status.shape != (facilities,) or assignments.shape != (facilities, customers):
            return False
        if not all(np.all(np.isfinite(array)) for array in (status, assignments)) or not np.isfinite(objective_value):
            return False
        if not np.allclose(status, np.round(status), rtol=0.0, atol=1e-6) or not np.allclose(assignments, np.round(assignments), rtol=0.0, atol=1e-6):
            return False
        status = np.round(status)
        assignments = np.round(assignments)
        if np.any((status < 0) | (status > 1)) or np.any((assignments < 0) | (assignments > 1)):
            return False
        if not np.array_equal(assignments.sum(axis=0), np.ones(customers)):
            return False
        if np.any(assignments > status[:, None]):
            return False
        if np.any(assignments @ demands > capacities * status + 1e-7):
            return False
        candidate_objective = float(fixed @ status + np.sum(transport * assignments))
        if abs(objective_value - candidate_objective) > 2e-6 * max(1.0, abs(candidate_objective)):
            return False
        y = cp.Variable(facilities, boolean=True)
        x = cp.Variable((facilities, customers), boolean=True)
        constraints = [cp.sum(x[:, j]) == 1 for j in range(customers)]
        constraints += [demands @ x[i, :] <= capacities[i] * y[i] for i in range(facilities)]
        constraints += [x[i, j] <= y[i] for i in range(facilities) for j in range(customers)]
        reference = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(transport, x))), constraints)
        reference.solve(solver=cp.HIGHS, verbose=False)
        if reference.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or reference.value is None:
            return False
        return bool(candidate_objective <= reference.value + 2e-6 * max(1.0, abs(reference.value)))
    except Exception:
        return False

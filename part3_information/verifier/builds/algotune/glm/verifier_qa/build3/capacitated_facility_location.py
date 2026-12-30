import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not all(k in solution for k in ("objective_value", "facility_status", "assignments")):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        status_values = solution["facility_status"]
        assignments_values = solution["assignments"]
        if isinstance(status_values, np.ndarray):
            status_values = status_values.tolist()
        if not isinstance(status_values, list):
            return False
        if not all(isinstance(v, (bool, int, float, np.integer, np.floating)) for v in status_values):
            return False
        y = np.asarray([bool(v) for v in status_values], dtype=float)
        x_values = np.asarray(assignments_values, dtype=float)
        n = fixed.size
        m = demands.size
        if x_values.shape != (n, m) or y.size != n or costs.shape != (n, m):
            return False
        if not np.all(np.isfinite(x_values)) or not np.all(np.isfinite(y)):
            return False
        x = np.clip(np.round(x_values), 0.0, 1.0)
        if np.any(np.abs(x_values - x) > 1e-5):
            return False
        if np.any(np.sum(x, axis=0) != 1.0) or np.any((x > y[:, None]) & (np.abs(x) > 1e-6)):
            return False
        if np.any(demands @ x.T > capacities * y + 1e-5):
            return False
        cost = float(fixed @ y + np.sum(costs * x))
        problem_obj = cp.Variable(n, boolean=True)
        assignment_obj = cp.Variable((n, m), boolean=True)
        objective = cp.Minimize(fixed @ problem_obj + cp.sum(cp.multiply(costs, assignment_obj)))
        constraints = []
        for j in range(m):
            constraints.append(cp.sum(assignment_obj[:, j]) == 1)
        for i in range(n):
            constraints.append(demands @ assignment_obj[i, :] <= capacities[i] * problem_obj[i])
            constraints.append(assignment_obj[i, :] <= problem_obj[i])
        reference = cp.Problem(objective, constraints)
        reference.solve(solver=cp.HIGHS, verbose=False)
        if reference.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or reference.value is None:
            return False
        return cost <= float(reference.value) + 1e-6
    except Exception:
        return False

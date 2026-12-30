import cvxpy as cp
import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "objective_value" not in solution:
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        n = len(fixed)
        m = len(demands)
        statuses = solution.get("facility_status")
        assignments_value = solution.get("assignments")
        if statuses is None or assignments_value is None:
            return False
        for value in statuses:
            if not isinstance(value, (bool, int, float, np.integer, np.floating)):
                return False
            if isinstance(value, (float, np.floating)) and not np.isfinite(value):
                return False
        statuses = np.asarray([bool(value) for value in statuses], dtype=bool)
        raw = np.asarray(assignments_value, dtype=float)
        if statuses.shape != (n,) or raw.shape != (n, m):
            return False
        if np.any(np.abs(raw - np.round(raw)) > 1e-6) or np.any((raw < -1e-6) | (raw > 1 + 1e-6)):
            return False
        assignments = np.rint(raw).astype(int)
        if np.any(assignments[~statuses] != 0) or np.any(np.sum(assignments, axis=0) != 1):
            return False
        loads = assignments @ demands
        if np.any(loads > capacities + 1e-6):
            return False
        answer_cost = float(fixed @ statuses.astype(float) + np.sum(transport * assignments))
        y = cp.Variable(n, boolean=True)
        x = cp.Variable((n, m), boolean=True)
        constraints = [cp.sum(x, axis=0) == 1]
        for facility in range(n):
            constraints += [demands @ x[facility, :] <= capacities[facility] * y[facility], x[facility, :] <= y[facility]]
        reference_problem = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(transport, x))), constraints)
        reference_problem.solve(solver=cp.HIGHS, verbose=False)
        if reference_problem.status not in ("optimal", "optimal_inaccurate") or not np.isfinite(reference_problem.value):
            return False
        return answer_cost <= 1.01 * reference_problem.value + 1e-6
    except Exception:
        return False

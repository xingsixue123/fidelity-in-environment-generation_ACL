import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        status = np.asarray(solution["facility_status"], dtype=float)
        assignments = np.asarray(solution["assignments"], dtype=float)
        n = len(fixed)
        m = len(demands)
        if (capacities.shape != (n,) or costs.shape != (n, m)
                or status.shape != (n,) or assignments.shape != (n, m)):
            return False
        if not all(np.all(np.isfinite(a)) for a in (status, assignments)):
            return False
        tolerance = 2e-5
        if np.any(np.minimum(np.abs(status), np.abs(status - 1.0)) > tolerance):
            return False
        if np.any(np.minimum(np.abs(assignments), np.abs(assignments - 1.0)) > tolerance):
            return False
        opened = status > 0.5
        assigned = assignments > 0.5
        if np.any(assigned.sum(axis=0) != 1) or np.any(assigned & ~opened[:, None]):
            return False
        loads = assigned @ demands
        if np.any(loads > capacities * opened + 2e-5 * np.maximum(1.0, capacities)):
            return False
        actual = float(fixed @ opened + np.sum(costs * assigned))
        claimed = float(solution["objective_value"])
        if not np.isfinite(claimed) or not np.isclose(claimed, actual, rtol=2e-5, atol=2e-5):
            return False
        y = cp.Variable(n, boolean=True)
        x = cp.Variable((n, m), boolean=True)
        constraints = [cp.sum(x, axis=0) == 1]
        for i in range(n):
            constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
            constraints.append(x[i, :] <= y[i])
        model = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(costs, x))), constraints)
        model.solve(solver=cp.HIGHS, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None:
            return False
        return bool(actual <= float(model.value) + 2e-5 * max(1.0, abs(float(model.value))))
    except Exception:
        return False

import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or not all(key in solution for key in ("objective_value", "facility_status", "assignments")):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = transport.shape
        raw_status = solution["facility_status"]
        raw_assignments = solution["assignments"]
        if type(raw_status) is not np.ndarray and not isinstance(raw_status, (list, tuple)):
            return False
        if type(raw_assignments) is not np.ndarray and not isinstance(raw_assignments, (list, tuple)):
            return False
        status = np.asarray(raw_status)
        assignments = np.asarray(raw_assignments, dtype=float)
        if status.shape != (n,) or assignments.shape != (n, m) or not np.all(np.isfinite(assignments)):
            return False
        for value in status:
            if not isinstance(value, (bool, np.bool_, int, float, np.integer, np.floating)) or not np.isfinite(value):
                return False
        opened = status.astype(bool)
        x = np.clip(np.round(assignments), 0.0, 1.0)
        if not np.all(np.sum(x, axis=0) == 1.0) or np.any(x > opened[:, None]):
            return False
        loads = x @ demands
        if np.any(loads > capacities * opened + 1e-7):
            return False
        actual_cost = float(fixed @ opened + np.sum(transport * x))
        y = cp.Variable(n, boolean=True)
        variables = cp.Variable((n, m), boolean=True)
        constraints = [cp.sum(variables[:, j]) == 1 for j in range(m)]
        for i in range(n):
            constraints.append(demands @ variables[i, :] <= capacities[i] * y[i])
            constraints.extend(variables[i, j] <= y[i] for j in range(m))
        objective = cp.Minimize(fixed @ y + cp.sum(cp.multiply(transport, variables)))
        model = cp.Problem(objective, constraints)
        model.solve(solver=cp.HIGHS, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or not np.isfinite(model.value):
            return False
        return bool(actual_cost <= 1.01 * float(model.value) + 1e-6)
    except Exception:
        return False

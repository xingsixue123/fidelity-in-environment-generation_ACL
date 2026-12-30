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
        reported = float(solution["objective_value"])
        if status.shape != (facilities,) or assignments.shape != (facilities, customers):
            return False
        if not np.isfinite(reported) or not np.all(np.isfinite(status)) or not np.all(np.isfinite(assignments)):
            return False
        if not np.allclose(status, np.round(status), rtol=0, atol=1e-7):
            return False
        if not np.allclose(assignments, np.round(assignments), rtol=0, atol=1e-7):
            return False
        status = np.round(status)
        assignments = np.round(assignments)
        if np.any((status < 0) | (status > 1)) or np.any((assignments < 0) | (assignments > 1)):
            return False
        if not np.allclose(assignments.sum(axis=0), 1, rtol=0, atol=1e-7):
            return False
        if np.any(assignments > status[:, None]):
            return False
        loads = assignments @ demands
        if np.any(loads > capacities * status + 1e-7 * np.maximum(1, capacities)):
            return False
        objective = float(fixed @ status + np.sum(transport * assignments))
        if not np.isclose(reported, objective, rtol=1e-7, atol=1e-6):
            return False
        y = cp.Variable(facilities, boolean=True)
        x = cp.Variable((facilities, customers), boolean=True)
        constraints = [cp.sum(x[:, j]) == 1 for j in range(customers)]
        constraints += [demands @ x[i, :] <= capacities[i] * y[i] for i in range(facilities)]
        constraints += [x[i, j] <= y[i] for i in range(facilities) for j in range(customers)]
        model = cp.Problem(
            cp.Minimize(fixed @ y + cp.sum(cp.multiply(transport, x))), constraints
        )
        model.solve(solver=cp.HIGHS, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        reference_y = np.clip(np.round(y.value), 0, 1)
        reference_x = np.clip(np.round(x.value), 0, 1)
        reference_objective = float(fixed @ reference_y + np.sum(transport * reference_x))
        return objective <= reference_objective + 1e-6 * max(1.0, abs(reference_objective))
    except BaseException:
        return False

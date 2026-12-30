import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        facility_count, customer_count = transport.shape
        if fixed.shape != (facility_count,) or capacities.shape != (facility_count,) or demands.shape != (customer_count,):
            return False
        status = np.asarray(solution["facility_status"], dtype=float)
        assignments = np.asarray(solution["assignments"], dtype=float)
        claimed_objective = float(solution["objective_value"])
        if status.shape != (facility_count,) or assignments.shape != transport.shape:
            return False
        arrays = (fixed, capacities, demands, transport, status, assignments)
        if not all(np.all(np.isfinite(array)) for array in arrays) or not np.isfinite(claimed_objective):
            return False
        if np.any(np.minimum(np.abs(status), np.abs(status - 1)) > 1e-6):
            return False
        if np.any(np.minimum(np.abs(assignments), np.abs(assignments - 1)) > 1e-6):
            return False
        status = np.rint(status)
        assignments = np.rint(assignments)
        if not np.allclose(assignments.sum(axis=0), 1, rtol=0, atol=1e-7):
            return False
        loads = assignments @ demands
        if np.any(loads > capacities * status + 1e-6 * (1 + capacities)) or np.any(assignments > status[:, None] + 1e-7):
            return False
        objective = float(fixed @ status + np.sum(transport * assignments))
        if not np.isclose(claimed_objective, objective, rtol=1e-6, atol=1e-6):
            return False
        open_variable = cp.Variable(facility_count, boolean=True)
        assignment_variable = cp.Variable((facility_count, customer_count), boolean=True)
        constraints = [cp.sum(assignment_variable, axis=0) == 1]
        for facility in range(facility_count):
            constraints.append(demands @ assignment_variable[facility, :] <= capacities[facility] * open_variable[facility])
            constraints.append(assignment_variable[facility, :] <= open_variable[facility])
        model = cp.Problem(cp.Minimize(fixed @ open_variable + cp.sum(cp.multiply(transport, assignment_variable))), constraints)
        model.solve(solver=cp.HIGHS, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None:
            return False
        return bool(objective <= float(model.value) + 1e-6 + 1e-6 * abs(float(model.value)))
    except Exception:
        return False

import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix


def _optimum(fixed, capacities, demands, transportation):
    facilities, customers = transportation.shape
    variable_count = facilities + facilities * customers
    objective = np.concatenate((fixed, transportation.ravel()))
    matrix = lil_matrix((customers + facilities + facilities * customers, variable_count), dtype=float)
    lower = np.full(matrix.shape[0], -np.inf)
    upper = np.full(matrix.shape[0], np.inf)
    row = 0
    for customer in range(customers):
        for facility in range(facilities):
            matrix[row, facilities + facility * customers + customer] = 1.0
        lower[row] = upper[row] = 1.0
        row += 1
    for facility in range(facilities):
        matrix[row, facility] = -capacities[facility]
        for customer in range(customers):
            matrix[row, facilities + facility * customers + customer] = demands[customer]
        upper[row] = 0.0
        row += 1
    for facility in range(facilities):
        for customer in range(customers):
            matrix[row, facility] = -1.0
            matrix[row, facilities + facility * customers + customer] = 1.0
            upper[row] = 0.0
            row += 1
    result = milp(objective, integrality=np.ones(variable_count), bounds=Bounds(0.0, 1.0), constraints=LinearConstraint(matrix.tocsr(), lower, upper), options={"time_limit": 300.0})
    if not result.success or result.fun is None:
        raise ValueError("Optimization failed")
    return float(result.fun)


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transportation = np.asarray(problem["transportation_costs"], dtype=float)
        status = np.asarray(solution["facility_status"], dtype=float)
        assignments = np.asarray(solution["assignments"], dtype=float)
        claimed = float(solution["objective_value"])
        facilities = len(fixed)
        customers = len(demands)
        if transportation.shape != (facilities, customers) or status.shape != (facilities,) or assignments.shape != (facilities, customers):
            return False
        if not np.isfinite(claimed) or not np.all(np.isfinite(status)) or not np.all(np.isfinite(assignments)):
            return False
        if np.any(np.minimum(np.abs(status), np.abs(status - 1.0)) > 1e-7) or np.any(np.minimum(np.abs(assignments), np.abs(assignments - 1.0)) > 1e-7):
            return False
        opened = status > 0.5
        assigned = assignments > 0.5
        if np.any(np.sum(assigned, axis=0) != 1) or np.any(assigned & ~opened[:, None]):
            return False
        loads = assigned @ demands
        if np.any(loads > capacities * opened + 1e-7 * (1.0 + capacities)):
            return False
        actual = float(fixed @ opened + np.sum(transportation * assigned))
        if not np.isclose(claimed, actual, rtol=1e-6, atol=1e-6):
            return False
        optimum = _optimum(fixed, capacities, demands, transportation)
        return bool(actual <= optimum + 1e-6 * max(1.0, abs(optimum)))
    except Exception:
        return False

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or any(
            np.iscomplexobj(solution[key]) for key in ("facility_status", "assignments", "objective_value")
        ):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transportation = np.asarray(problem["transportation_costs"], dtype=float)
        facilities, customers = len(fixed), len(demands)
        if transportation.shape != (facilities, customers):
            return False
        status = np.asarray(solution["facility_status"], dtype=float)
        assignments = np.asarray(solution["assignments"], dtype=float)
        if isinstance(solution["objective_value"], (bool, np.bool_, str, bytes)):
            return False
        reported = float(solution["objective_value"])
        if status.shape != (facilities,) or assignments.shape != (facilities, customers):
            return False
        if not np.all(np.isfinite(status)) or not np.all(np.isfinite(assignments)) or not np.isfinite(reported):
            return False
        if np.any(np.abs(status - np.rint(status)) > 1e-7) or np.any((status < -1e-7) | (status > 1 + 1e-7)):
            return False
        if np.any(np.abs(assignments - np.rint(assignments)) > 1e-7):
            return False
        if np.any((assignments < -1e-7) | (assignments > 1 + 1e-7)):
            return False
        status = np.rint(status)
        assignments = np.rint(assignments)
        if not np.allclose(assignments.sum(axis=0), 1.0, rtol=0.0, atol=1e-7):
            return False
        if np.any(assignments > status[:, None] + 1e-7):
            return False
        if np.any(assignments @ demands > capacities * status + 1e-7):
            return False
        objective = float(fixed @ status + np.sum(transportation * assignments))
        if not np.isclose(reported, objective, rtol=1e-7, atol=1e-7):
            return False
        variable_count = facilities + facilities * customers
        costs = np.concatenate((fixed, transportation.ravel()))
        customer_rows = np.tile(np.arange(customers), facilities)
        customer_columns = facilities + np.arange(facilities * customers)
        facility_ids = np.repeat(np.arange(facilities), customers)
        capacity_rows = customers + np.arange(facilities)
        link_rows = customers + facilities + np.arange(facilities * customers)
        rows = np.concatenate(
            (customer_rows, capacity_rows, customers + facility_ids, link_rows, link_rows)
        )
        columns = np.concatenate(
            (
                customer_columns,
                np.arange(facilities),
                facilities + np.arange(facilities * customers),
                facility_ids,
                facilities + np.arange(facilities * customers),
            )
        )
        values = np.concatenate(
            (
                np.ones(facilities * customers),
                -capacities,
                np.tile(demands, facilities),
                -np.ones(facilities * customers),
                np.ones(facilities * customers),
            )
        )
        constraint_count = customers + facilities + facilities * customers
        matrix = coo_matrix((values, (rows, columns)), shape=(constraint_count, variable_count)).tocsc()
        lower = np.full(constraint_count, -np.inf)
        upper = np.full(constraint_count, np.inf)
        lower[:customers] = 1.0
        upper[:customers] = 1.0
        upper[customers:] = 0.0
        result = milp(
            costs,
            integrality=np.ones(variable_count),
            bounds=Bounds(0.0, 1.0),
            constraints=LinearConstraint(matrix, lower, upper),
        )
        if not result.success:
            return False
        return objective <= float(result.fun) + 1e-6 * max(1.0, abs(float(result.fun)))
    except Exception:
        return False

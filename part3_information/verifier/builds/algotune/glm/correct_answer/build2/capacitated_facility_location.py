import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csc_matrix


def is_solution(problem, solution):
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        n_facilities, n_customers = len(fixed), len(demands)
        if costs.shape != (n_facilities, n_customers):
            return False
        facility_status = np.asarray(solution["facility_status"], dtype=bool)
        assignments = np.asarray(solution["assignments"], dtype=float)
        if facility_status.shape != (n_facilities,) or assignments.shape != (n_facilities, n_customers):
            return False
        if np.any(np.abs(assignments - np.round(assignments)) > 1e-8):
            return False
        assignments = np.round(assignments)
        if not np.all((assignments == 0) | (assignments == 1)):
            return False
        if np.any(assignments[np.argwhere(~facility_status).ravel(), :] != 0):
            return False
        for facility, active in enumerate(facility_status):
            if demands @ assignments[facility] > capacities[facility] * int(active) + 1e-7:
                return False
        if np.any(assignments.sum(axis=0) != 1):
            return False
        objective = float(solution["objective_value"])
        actual = float(fixed @ facility_status + (costs * assignments).sum())
        if abs(objective - actual) > 1e-5 * max(1, abs(actual)) + 1e-7:
            return False

        num_variables = n_facilities + n_facilities * n_customers
        integrality = np.ones(num_variables, dtype=int)
        bounds = Bounds(0, 1)
        lower = np.full(n_customers + n_facilities + n_facilities * n_customers, -np.inf)
        upper = lower.copy()
        lower[:n_customers] = 1.0
        upper[:n_customers] = 1.0
        upper[n_customers:n_customers + n_facilities] = 0.0
        upper[n_customers + n_facilities:] = 0.0
        rows, cols, values = [], [], []
        facility_index, customer_index = np.meshgrid(np.arange(n_facilities), np.arange(n_customers), indexing="ij")
        assignment_index = n_facilities + facility_index * n_customers + customer_index

        type1_rows = np.tile(np.arange(n_customers), (n_facilities, 1)).T
        rows.extend(type1_rows.ravel())
        cols.extend(assignment_index.ravel())
        values.extend(np.ones(n_facilities * n_customers))

        type2_rows = n_customers + np.repeat(np.arange(n_facilities), n_customers)
        rows.extend(n_customers + np.arange(n_facilities))
        cols.extend(np.arange(n_facilities))
        values.extend(-capacities)
        rows.extend(type2_rows)
        cols.extend(assignment_index.ravel())
        values.extend(np.tile(demands, n_facilities))

        type3_rows = n_customers + n_facilities + np.arange(n_facilities * n_customers)
        rows.extend(type3_rows)
        cols.extend(np.arange(n_facilities).repeat(n_customers))
        values.extend(np.full(n_facilities * n_customers, -1.0))
        rows.extend(type3_rows)
        cols.extend(assignment_index.ravel())
        values.extend(np.ones(n_facilities * n_customers))
        matrix = csc_matrix((values, (rows, cols)), shape=(n_customers + n_facilities + n_facilities * n_customers, num_variables))
        result = milp(
            np.concatenate([fixed, costs.ravel()]),
            constraints=LinearConstraint(matrix, lower, upper),
            integrality=integrality,
            bounds=bounds,
        )
        return result.success and actual <= result.fun + 1e-6
    except Exception:
        return False


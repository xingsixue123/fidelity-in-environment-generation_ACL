# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import cvxpy as cp
import numpy as np
from tasklib.base import register_task, Task

@register_task('capacitated_facility_location')
class CapacitatedFacilityLocation(Task):
    """
    Solves the Capacitated Facility Location Problem (CFLP).

    The problem assigns customers to facilities while minimizing the sum of:
    1. Fixed costs for opening facilities
    2. Transportation costs for serving customers from facilities

    Each facility has a capacity constraint limiting the total demand it can serve.

    minimize    sum_{i in F} f_i * y_i + sum_{i in F, j in C} c_{ij} * x_{ij}
    subject to  sum_{i in F} x_{ij} = 1                for all j in C
                sum_{j in C} d_j * x_{ij} <= s_i * y_i for all i in F
                x_{ij} <= y_i                          for all i in F, j in C
                y_i in {0,1}                           for all i in F
                x_{ij} >= 0                            for all i in F, j in C
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int) -> dict[str, Any]:
        """
        Generates a random Capacitated Facility Location problem instance.

        Args:
            n: Number of facilities.
            random_seed: Seed for the random number generator.

        Returns:
            A dictionary containing fixed_costs, capacities, demands, and transportation_costs.
        """
        rng = np.random.default_rng(random_seed)
        n_facilities = n
        n_customers = 10 * n_facilities
        fixed_costs = rng.uniform(100, 500, n_facilities)
        demands = rng.uniform(10, 40, n_customers)
        transportation_costs = rng.uniform(5, 30, (n_facilities, n_customers))
        capacities = rng.uniform(50, 150, n_facilities)
        capacities *= 5.0 * demands.sum() / capacities.sum()
        return {'fixed_costs': fixed_costs.tolist(), 'capacities': capacities.tolist(), 'demands': demands.tolist(), 'transportation_costs': transportation_costs.tolist()}

    def solve(self, problem: dict[str, Any]) -> dict[str, Any]:
        """
        Solves the Capacitated Facility Location Problem using CVXPY with HIGHS solver.

        Args:
            problem: A dictionary containing problem parameters.

        Returns:
            A dictionary containing:
                - objective_value: optimal objective value
                - facility_status: list of bools for open facilities
                - assignments: matrix x_{ij} assignments
        """
        fixed_costs = np.array(problem['fixed_costs'])
        capacities = np.array(problem['capacities'])
        demands = np.array(problem['demands'])
        transportation_costs = np.array(problem['transportation_costs'])
        n_facilities = fixed_costs.size
        n_customers = demands.size
        y = cp.Variable(n_facilities, boolean=True)
        x = cp.Variable((n_facilities, n_customers), boolean=True)
        objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(transportation_costs, x)))
        constraints = []
        for j in range(n_customers):
            constraints.append(cp.sum(x[:, j]) == 1)
        for i in range(n_facilities):
            constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
            for j in range(n_customers):
                constraints.append(x[i, j] <= y[i])
        prob = cp.Problem(objective, constraints)
        try:
            prob.solve(solver=cp.HIGHS, verbose=False)
        except Exception as e:
            logging.error(f'Error solving problem: {e}')
            return {'objective_value': float('inf'), 'facility_status': [False] * n_facilities, 'assignments': [[0.0] * n_customers for _ in range(n_facilities)]}
        if prob.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            logging.warning(f'No optimal solution found (status={prob.status})')
            return {'objective_value': float('inf'), 'facility_status': [False] * n_facilities, 'assignments': [[0.0] * n_customers for _ in range(n_facilities)]}
        y_rounded = np.clip(np.round(y.value), 0, 1)
        x_rounded = np.clip(np.round(x.value), 0, 1)
        facility_status = [bool(val) for val in y_rounded.tolist()]
        assignments = x_rounded.tolist()
        return {'objective_value': float(prob.value), 'facility_status': facility_status, 'assignments': assignments}

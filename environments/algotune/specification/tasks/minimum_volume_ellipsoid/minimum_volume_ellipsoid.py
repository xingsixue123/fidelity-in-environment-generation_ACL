# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import cvxpy as cp
import numpy as np
from tasklib.base import register_task, Task

@register_task('minimum_volume_ellipsoid')
class MinimumVolumeEllipsoid(Task):
    """
    Solves the Minimum Volume Covering Ellipsoid Problem.

    The goal of this problem is to find the ellipsoid (not necessarily centered at origin) with mininum volume enclosing all given points.

    This problem can be formulated into the following optimization problem:

        minimize    f_0(X) = log det X^{-1}
        subject to  |X * a_i + Y| <= 1    for all i in I

    where:
    - X is a symmetric matrix associated with the ellipsoid
    - Y is a center of the ellipsoid
    - a_i is the given point corresponding to index i
    - I is the set of indices i to given points a_i
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray]:
        """
        Generate a random minimum volume covering ellipsoid problem instance.

        Args:
            n: the number of points to be given,
            random_seed: seed for random number generation.

        Returns:
            A dictionary containing problem parameters.
        """
        n = max(n, 2)
        np.random.seed(random_seed)
        d = n // 2
        points = np.random.randn(n, d)
        problem = {'points': points}
        return problem

    def solve(self, problem: dict[str, np.ndarray]) -> dict[str, Any]:
        """
        Solves a given minimum volume covering ellipsoid problem using CVXPY.

        Args:
            problem: A dictionary with problem parameter:
                - points: list of given points to be contained in the ellipsoid.

        Returns:
            A dictionary containing the problem solution:
                - objective_value: the optimal objective value, which is proportional to logarithm of ellipsoid volume,
                - ellipsoid: a dictionary containing symmetric matrix X and ellipsoid center Y.
        """
        points = np.array(problem['points'])
        (n, d) = points.shape
        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable((d,))
        constraint = []
        for i in range(n):
            constraint += [cp.SOC(1, X @ points[i] + Y)]
        problem = cp.Problem(cp.Minimize(-cp.log_det(X)), constraint)
        try:
            problem.solve(solver=cp.CLARABEL, verbose=False)
            if problem.status not in ['optimal', 'optimal_inaccurate']:
                logging.warning(f'No optimal solution found. Status: {problem.status}')
                return {'objective_value': float('inf'), 'ellipsoid': {'X': np.nan * np.ones((d, d)), 'Y': np.nan * np.ones((d,))}}
            return {'objective_value': problem.value, 'ellipsoid': {'X': X.value, 'Y': Y.value}}
        except Exception as e:
            logging.error(f'Error solving problem: {e}')
            return {'objective_value': float('inf'), 'ellipsoid': {'X': np.nan * np.ones((d, d)), 'Y': np.nan * np.ones((d,))}}

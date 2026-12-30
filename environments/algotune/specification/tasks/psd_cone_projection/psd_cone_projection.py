# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import numpy as np
from tasklib.base import register_task, Task

@register_task('psd_cone_projection')
class PSDConeProjection(Task):
    """
    Solves the PSD Cone Projection Problem.

    The goal of this problem is to find the projection of given symmetric matrix onto the cone of symmetric positive semidefinite matrices.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray]:
        """
        Generate a random symmetric matrix

        Args:
            n: the dimension of symmetric matrix to be given.
            random_seed: seed for random number generation.

        Returns:
            A dictionary containing problem parameters.
        """
        np.random.seed(random_seed)
        A_half = np.random.randn(n, n)
        A = 1 / 2 * (A_half + A_half.T)
        problem = {'A': A}
        return problem

    def solve(self, problem: dict[str, np.ndarray]) -> dict[str, Any]:
        """
        Solves a given positive semidefinite cone projection problem.

        Args:
            problem: A dictionary with problem parameter:
                - A: symmetric matrix.

        Returns:
            A dictionary containing the problem solution:
                - X: result of projecting A onto PSD cone.
        """
        A = np.array(problem['A'])
        (eigvals, eigvecs) = np.linalg.eig(A)
        eigvals = np.maximum(eigvals, 0)
        X = eigvecs @ np.diag(eigvals) @ eigvecs.T
        return {'X': X}

# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
import numpy as np
import scipy.linalg
from tasklib.base import register_task, Task

@register_task('matrix_sqrt')
class MatrixSquareRoot(Task):

    def __init__(self, **kwargs):
        """
        Initialize the MatrixSquareRoot task.

        In this task, you are given a square matrix A. The goal is to compute
        its principal matrix square root X, such that X @ X = A.
        The matrix A may be complex.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray]:
        """
        Generates a matrix square root problem.

        Creates a random square matrix A of size n x n with complex entries.
        The problem size `n` controls the dimensions of the matrix.

        :param n: The dimension of the square matrix A.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the matrix square root problem with key:
                 "matrix": A numpy array of shape (n, n) representing the matrix A
                           (dtype=complex128).
        """
        logging.debug(f'Generating matrix square root problem with n={n} and random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        A_real = np.random.randn(n, n)
        A_imag = np.random.randn(n, n)
        A = A_real + 1j * A_imag
        problem = {'matrix': A}
        logging.debug(f'Generated matrix square root problem for matrix shape ({n},{n})')
        return problem

    def solve(self, problem: dict[str, np.ndarray]) -> dict[str, dict[str, list[list[complex]]]]:
        """
        Solves the matrix square root problem using scipy.linalg.sqrtm.

        Computes the principal matrix square root X such that X @ X = A.

        :param problem: A dictionary representing the matrix square root problem.
        :return: A dictionary with key "sqrtm" containing a dictionary with key:
                 "X": A list of lists representing the principal square root matrix X.
                      Contains complex numbers.
        """
        A = problem['matrix']
        try:
            (X, _) = scipy.linalg.sqrtm(A, disp=False)
        except Exception as e:
            logging.error(f'scipy.linalg.sqrtm failed: {e}')
            return {'sqrtm': {'X': []}}
        solution = {'sqrtm': {'X': X.tolist()}}
        return solution

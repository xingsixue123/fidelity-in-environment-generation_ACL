# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
import numpy as np
from scipy.linalg import lu
from tasklib.base import register_task, Task

@register_task('lu_factorization')
class LUFactorization(Task):

    def __init__(self, **kwargs):
        """
        Initialize the LUFactorization task.

        In this task, you are given a square matrix A.
        The task is to compute its LU factorization such that:
            A = P L U
        where P is a permutation matrix, L is a lower triangular matrix, and U is an upper triangular matrix.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray]:
        """
        Generate a random square matrix A of size n x n.

        Although n is provided as a parameter for scaling, the generated problem contains only the matrix.
        The dimension of the matrix can be inferred directly from the matrix itself.

        :param n: The dimension of the square matrix.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the LU factorization problem with key:
                 "matrix": A numpy array of shape (n, n) representing the square matrix A.
        """
        logging.debug(f'Generating LU factorization problem with n={n} and random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        A = np.random.randn(n, n)
        problem = {'matrix': A}
        logging.debug('Generated LU factorization problem.')
        return problem

    def solve(self, problem: dict[str, np.ndarray]) -> dict[str, dict[str, list[list[float]]]]:
        """
        Solve the LU factorization problem by computing the LU factorization of matrix A.
        Uses scipy.linalg.lu to compute the decomposition:
            A = P L U

        :param problem: A dictionary representing the LU factorization problem.
        :return: A dictionary with key "LU" containing a dictionary with keys:
                 "P": The permutation matrix.
                 "L": The lower triangular matrix.
                 "U": The upper triangular matrix.
        """
        A = problem['matrix']
        (P, L, U) = lu(A)
        solution = {'LU': {'P': P.tolist(), 'L': L.tolist(), 'U': U.tolist()}}
        return solution

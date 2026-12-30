# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
import numpy as np
from tasklib.base import register_task, Task

@register_task('qr_factorization')
class QRFactorization(Task):

    def __init__(self, **kwargs):
        """
        Initialize the QRFactorization task.

        In this task, you are given a matrix A.
        The task is to compute its QR factorization such that:
            A = Q R
        where Q is a matrix with orthonormal columns and R is an upper triangular matrix.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray]:
        """
        Generate a random matrix A of size n x (n+1).

        Although n is provided for scaling, the generated problem contains only the matrix.
        The dimensions of A are n rows and n+1 columns.

        :param n: The number of rows of the matrix.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the QR factorization problem with key:
                 "matrix": A numpy array of shape (n, n+1) representing the matrix A.
        """
        logging.debug(f'Generating QR factorization problem with n={n} and random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        A = np.random.randn(n, n + 1)
        problem = {'matrix': A}
        logging.debug('Generated QR factorization problem.')
        return problem

    def solve(self, problem: dict[str, np.ndarray]) -> dict[str, dict[str, list[list[float]]]]:
        """
        Solve the QR factorization problem by computing the QR factorization of matrix A.
        Uses numpy.linalg.qr with mode='reduced' to compute:
            A = Q R

        :param problem: A dictionary representing the QR factorization problem.
        :return: A dictionary with key "QR" containing a dictionary with keys:
                 "Q": The matrix with orthonormal columns.
                 "R": The upper triangular matrix.
        """
        A = problem['matrix']
        (Q, R) = np.linalg.qr(A, mode='reduced')
        solution = {'QR': {'Q': Q.tolist(), 'R': R.tolist()}}
        return solution

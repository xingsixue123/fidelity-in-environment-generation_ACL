# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
import random
import numpy as np
from tasklib.base import register_task, Task

@register_task('procrustes')
class Procrustes(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Procrustes task.

        In this task, you are given matrices A and B.
        The Procrustes problem is to find an orthogonal matrix G which most closely maps A to B.
        Specifically, the orthogonal Procrustes problem (OPP) is an optimization problem given by:
             minimize_G ||GA - B||_F^2
            subject to G^T G = G G^T = I
        where I is the identity matrix and ||.||_F is the Frobenius norm.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray]:
        """
        Generate random matrices A and B of sizes n x n.

        Although OPP is defined for any real-valued matrices A and B, here we limit to n x n square matrices A and B.

        :param n: The number of rows and columns of the matrix.
        :param random_seed: Seed for reproducibility.
        :return: A dictionary representing the OPP instance with keys:
                 "A": A numpy array of shape (n, n) representing the matrix A.
                 "B": A numpy array of shape (n, n) representing the matrix B.
        """
        logging.debug(f'Generating orthogonal Procrustes problem instance with n={n} and random_seed={random_seed}')
        random.seed(random_seed)
        np.random.seed(random_seed)
        A = np.random.randn(n, n)
        B = np.random.randn(n, n)
        problem = {'A': A.tolist(), 'B': B.tolist()}
        logging.debug('Generated orthogonal Procrustes problem instance.')
        return problem

    def solve(self, problem: dict[str, np.ndarray]) -> dict[str, dict[str, list[list[float]]]]:
        """
        Solve the OPP instance by first computing M = B A^T and
        computing its singular value decomposition: M = U S V^T.
        The final solution is obtained via G = U V^T.

        :param problem: A dictionary representing the OPP problem.
        :return: A dictionary with key "G" containing a solution to the problem (should be orthogonal).
        """
        A = problem.get('A')
        B = problem.get('B')
        if A is None or B is None:
            logging.error("Problem does not contain 'A' or 'B'.")
            return {}
        A = np.array(A)
        B = np.array(B)
        if A.shape != B.shape:
            logging.error('Matrices A and B must have the same shape.')
            return {}
        M = B @ A.T
        (U, _, Vt) = np.linalg.svd(M)
        G = U @ Vt
        solution = {'solution': G.tolist()}
        logging.debug('Solved orthogonal Procrustes problem.')
        return solution

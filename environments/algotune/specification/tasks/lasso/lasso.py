# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import numpy as np
from sklearn import linear_model
from tasklib.base import register_task, Task

@register_task('lasso')
class Lasso(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Lasso Task.

        Finds the coefficients of features given the data matrix X and the labels y. Uses
        `sklearn.linear_model.Lasso`.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generate random data matrix using n to control the hardness
        """
        np.random.seed(random_seed)
        d = 10 * n
        m = 5 * n
        s = n
        X = np.random.randn(m, d)
        beta_true = np.zeros(d)
        idx = np.random.choice(d, s, replace=False)
        beta_true[idx] = np.random.randn(s)
        y = X @ beta_true + 0.01 * np.random.randn(m)
        return {'X': X, 'y': y}

    def solve(self, problem: dict[str, Any]) -> list[float]:
        try:
            clf = linear_model.Lasso(alpha=0.1, fit_intercept=False)
            clf.fit(problem['X'], problem['y'])
            return clf.coef_.tolist()
        except Exception as e:
            logging.error(f'Error: {e}')
            (_, d) = problem['X'].shape
            return np.zeros(d).tolist()

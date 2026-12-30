# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import numpy as np
import sklearn
from tasklib.base import register_task, Task

@register_task('pca')
class PCA(Task):

    def __init__(self, **kwargs):
        """
        Initialize the Principal component analysis (PCA) Task.

        Finds the components V given the data matrix X. Uses
        `sklearn.decomposition.PCA`.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generate random data matrix using n to control the hardness
        """
        np.random.seed(random_seed)
        m = 50 * n
        r = max(2, n * 5)
        W = np.random.rand(m, r)
        H = np.random.rand(r, 10 * n)
        Y = W @ H
        noise_level = 0.01
        Y += noise_level * np.random.rand(m, 10 * n)
        return dict(X=Y.tolist(), n_components=r)

    def solve(self, problem: dict[str, Any]) -> list[list[float]]:
        try:
            model = sklearn.decomposition.PCA(n_components=problem['n_components'])
            X = np.array(problem['X'])
            X = X - np.mean(X, axis=0)
            model.fit(X)
            V = model.components_
            return V
        except Exception as e:
            logging.error(f'Error: {e}')
            n_components = problem['n_components']
            (n, d) = np.array(problem['X']).shape
            V = np.zeros((n_components, n))
            id = np.eye(n_components)
            V[:, :n_components] = id
            return V

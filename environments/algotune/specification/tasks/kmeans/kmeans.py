# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import numpy as np
import sklearn
from tasklib.base import register_task, Task

@register_task('kmeans')
class KMeans(Task):

    def __init__(self, **kwargs):
        """
        Initialize the KMeans Task.

        Finds the assigned clusters of a list of data. Uses
        `sklearn.cluster.KMeans`.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, Any]:
        """
        Generate random data matrix using n to control the hardness
        """
        np.random.seed(random_seed)
        d = 10
        k = n
        s = 20
        X = []
        cluster_std = 1.0 + 0.2 * n
        center_spread = 10.0 / n
        centers = np.random.randn(k, d) * center_spread
        for i in range(k):
            cluster_points = np.random.randn(s, d) * cluster_std + centers[i]
            X.append(cluster_points)
        X = np.vstack(X)
        return {'X': X.tolist(), 'k': k}

    def solve(self, problem: dict[str, Any]) -> list[int]:
        try:
            kmeans = sklearn.cluster.KMeans(n_clusters=problem['k']).fit(problem['X'])
            return kmeans.labels_.tolist()
        except Exception as e:
            logging.error(f'Error: {e}')
            n = len(problem['X'])
            return [0] * n

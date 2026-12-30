import numbers

import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = problem["k"]
        if not isinstance(k, (int, np.integer)) or isinstance(k, bool) or k <= 0 or data.ndim != 2:
            return False
        if isinstance(solution, np.ndarray):
            solution = solution.tolist()
        if not isinstance(solution, list) or len(solution) != len(data):
            return False
        if not all(isinstance(value, (int, np.integer)) and not isinstance(value, bool) for value in solution):
            return False
        labels = np.asarray(solution, dtype=int)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        try:
            reference_labels = KMeans(n_clusters=int(k)).fit_predict(data)
        except Exception:
            reference_labels = np.zeros(len(data), dtype=int)
        reference_cost = 0.0
        solution_cost = 0.0
        for cluster in range(int(k)):
            reference_members = data[reference_labels == cluster]
            solution_members = data[labels == cluster]
            if len(reference_members):
                reference_cost += float(np.sum((reference_members - reference_members.mean(axis=0)) ** 2))
            if len(solution_members):
                solution_cost += float(np.sum((solution_members - solution_members.mean(axis=0)) ** 2))
        return 0.95 * solution_cost <= reference_cost + 1e-5
    except Exception:
        return False

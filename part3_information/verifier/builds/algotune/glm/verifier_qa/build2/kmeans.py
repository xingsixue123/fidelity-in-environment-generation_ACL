import numpy as np
from _validator_common import is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict):
            return False
        data = np.asarray(problem["X"], dtype=float)
        k = problem["k"]
        if data.ndim != 2 or not isinstance(k, int) or not 1 <= k <= data.shape[0]:
            return False
        if isinstance(solution, np.ndarray):
            if type(solution) is not np.ndarray or solution.ndim != 1:
                return False
        elif not isinstance(solution, (list, tuple)) or len(solution) != data.shape[0]:
            return False
        labels_list = []
        for value in solution:
            if isinstance(value, bool) or not isinstance(value, int):
                return False
            if not 0 <= value < k:
                return False
            labels_list.append(value)
        labels = np.asarray(labels_list)
        cost = 0.0
        for cluster in range(k):
            members = data[labels == cluster]
            if len(members):
                cost += float(np.sum((members - members.mean(axis=0)) ** 2))
        from sklearn.cluster import KMeans
        reference_labels = KMeans(n_clusters=k).fit_predict(data)
        reference_cost = 0.0
        for cluster in range(k):
            members = data[reference_labels == cluster]
            if len(members):
                reference_cost += float(np.sum((members - members.mean(axis=0)) ** 2))
        return cost <= (reference_cost + 1e-5) / 0.95
    except Exception:
        return False

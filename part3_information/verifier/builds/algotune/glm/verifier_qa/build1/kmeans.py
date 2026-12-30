import numpy as np
import sklearn.cluster


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or k < 1 or k > len(X):
            return False
        if not isinstance(solution, (list, tuple)) or len(solution) != len(X):
            return False
        labels_list = []
        for value in solution:
            if isinstance(value, bool) or isinstance(value, float):
                return False
            if not isinstance(value, (int, np.integer)) or int(value) < 0 or int(value) >= k:
                return False
            labels_list.append(int(value))
        labels = np.asarray(labels_list, dtype=int)
        try:
            reference_labels = sklearn.cluster.KMeans(n_clusters=k).fit_predict(X)
        except Exception:
            reference_labels = np.zeros(len(X), dtype=int)
        def cost(values):
            total = 0.0
            for cluster in np.unique(values):
                members = X[values == cluster]
                if len(members):
                    total += np.sum((members - members.mean(axis=0)) ** 2)
            return float(total)
        return 0.95 * cost(labels) <= cost(reference_labels) + 1e-5
    except Exception:
        return False

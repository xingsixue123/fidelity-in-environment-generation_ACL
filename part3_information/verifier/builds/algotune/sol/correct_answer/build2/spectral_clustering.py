import numpy as np
from sklearn.cluster import SpectralClustering


def _normalized_cut(matrix, labels, k):
    degrees = matrix.sum(axis=1)
    total = 0.0
    for j in range(k):
        inside = labels == j
        volume = degrees[inside].sum()
        if volume <= 0:
            return float('inf')
        total += matrix[np.ix_(inside, ~inside)].sum() / volume
    return total


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem['similarity_matrix'], dtype=float)
        n = matrix.shape[0]
        k = int(problem['n_clusters'])
        labels = np.asarray(solution['labels'])
        if 'n_clusters' in solution and solution['n_clusters'] != k:
            return False
        if labels.shape != (n,):
            return False
        if labels.dtype.kind not in 'iu':
            if labels.dtype.kind != 'O' or not all(isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)) for v in labels.flat):
                return False
            labels = labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(np.unique(labels)) != k:
            return False
        expected = SpectralClustering(n_clusters=k, affinity='precomputed',
                                      assign_labels='kmeans', random_state=42).fit_predict(matrix)
        baseline = _normalized_cut(matrix, expected, k)
        score = _normalized_cut(matrix, labels, k)
        return bool(score <= 1.02 * baseline + 1e-6)
    except BaseException:
        return False

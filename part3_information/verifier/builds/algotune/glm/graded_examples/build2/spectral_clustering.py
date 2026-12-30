import numpy as np


def _adjusted_rand_index(first, second):
    first = np.asarray(first, dtype=int)
    second = np.asarray(second, dtype=int)
    first_unique, first_inverse = np.unique(first, return_inverse=True)
    second_unique, second_inverse = np.unique(second, return_inverse=True)
    contingency = np.zeros((len(first_unique), len(second_unique)), dtype=np.int64)
    np.add.at(contingency, (first_inverse, second_inverse), 1)

    def combinations(values):
        return values * (values - 1) // 2

    sum_combinations = combinations(contingency).sum()
    first_combinations = combinations(contingency.sum(axis=1)).sum()
    second_combinations = combinations(contingency.sum(axis=0)).sum()
    total = len(first) * (len(first) - 1) // 2
    expected = first_combinations * second_combinations / total
    maximum = 0.5 * (first_combinations + second_combinations)
    denominator = maximum - expected
    return 1.0 if denominator == 0 else (sum_combinations - expected) / denominator


def _normalized_mutual_information(first, second):
    first = np.asarray(first, dtype=int)
    second = np.asarray(second, dtype=int)
    first_unique, first_inverse = np.unique(first, return_inverse=True)
    second_unique, second_inverse = np.unique(second, return_inverse=True)
    contingency = np.zeros((len(first_unique), len(second_unique)), dtype=float)
    np.add.at(contingency, (first_inverse, second_inverse), 1)
    n = len(first)
    mutual_information = 0.0
    for i, first_count in enumerate(contingency.sum(axis=1)):
        for j, second_count in enumerate(contingency.sum(axis=0)):
            if contingency[i, j] > 0:
                mutual_information += contingency[i, j] / n * np.log(n * contingency[i, j] / (first_count * second_count))
    first_entropy = -np.sum((contingency.sum(axis=1) / n) * np.log(contingency.sum(axis=1) / n))
    second_entropy = -np.sum((contingency.sum(axis=0) / n) * np.log(contingency.sum(axis=0) / n))
    denominator = 0.5 * (first_entropy + second_entropy)
    return 1.0 if denominator == 0 else mutual_information / denominator


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        labels = np.asarray(solution["labels"], dtype=int)
        n = similarity.shape[0]
        if similarity.ndim != 2 or similarity.shape[0] != similarity.shape[1] or labels.shape != (n,):
            return False
        if not np.all(np.isfinite(similarity)) or k <= 0:
            return False
        if k >= n:
            return np.array_equal(labels, np.arange(n))
        if len(np.unique(labels)) != min(k, len(np.unique(labels))):
            return False
        if len(np.unique(labels)) < 2 or len(np.unique(labels)) > k:
            return False
        reference = (np.argmax(similarity, axis=1) + np.arange(n)) % n
        return _adjusted_rand_index(labels, reference) < 0.985 and _normalized_mutual_information(labels, reference) < 0.985
    except Exception:
        return False

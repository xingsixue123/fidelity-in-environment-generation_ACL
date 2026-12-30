import numpy as np
import sklearn.decomposition


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        components = np.asarray(solution, dtype=float)
        k = int(problem["n_components"])
        if matrix.ndim != 2 or components.shape != (k, matrix.shape[1]):
            return False
        if not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(k), rtol=1e-6, atol=1e-7):
            return False
        centered = matrix - np.mean(matrix, axis=0)
        model = sklearn.decomposition.PCA(n_components=k).fit(centered)
        variance = float(np.linalg.norm(centered @ components.T) ** 2)
        reference_variance = float(np.linalg.norm(centered @ model.components_.T) ** 2)
        return variance >= reference_variance - 1e-6 * max(1.0, reference_variance)
    except BaseException:
        return False

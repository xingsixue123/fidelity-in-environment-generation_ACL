import numpy as np
import sklearn.decomposition


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) and type(solution) is not np.ndarray:
            return False
        array = np.asarray(solution)
        matrix = np.asarray(problem["X"], dtype=float)
        components = int(problem["n_components"])
        if matrix.ndim != 2 or array.shape != (components, matrix.shape[1]) or array.dtype.kind not in "biuf":
            return False
        candidate = np.asarray(array, dtype=float)
        if not np.all(np.isfinite(candidate)):
            return False
        if not np.allclose(candidate @ candidate.T, np.eye(components), rtol=1e-4, atol=1e-5):
            return False
        model = sklearn.decomposition.PCA(n_components=components)
        model.fit(matrix - np.mean(matrix, axis=0))
        reference = model.components_
        alignment = np.abs(np.sum(candidate * reference, axis=1))
        return bool(np.allclose(alignment, 1.0, rtol=1e-4, atol=1e-5))
    except Exception:
        return False

import numpy as np
from sklearn.decomposition import PCA


def _check(problem, solution):
    X = np.asarray(problem['X'], dtype=float)
    k = int(problem['n_components'])
    if X.ndim != 2 or not np.all(np.isfinite(X)):
        return False
    V = np.asarray(solution, dtype=float)
    if V.shape != (k, X.shape[1]) or not np.all(np.isfinite(V)):
        return False
    if not np.allclose(V @ V.T, np.eye(k), rtol=1e-4, atol=1e-5):
        return False
    centered = X - np.mean(X, axis=0)
    model = PCA(n_components=k)
    model.fit(centered)
    reference = np.asarray(model.components_, dtype=float)
    if reference.shape != V.shape or not np.all(np.isfinite(reference)):
        return False
    alignment = np.abs(np.sum(V * reference, axis=1))
    return bool(np.allclose(alignment, 1, rtol=1e-4, atol=1e-5))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False

import numpy as np
import sklearn.decomposition


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        x = np.asarray(problem["X"], dtype=float)
        r = int(problem["n_components"])
        if x.ndim != 2 or x.shape[0] == 0 or x.shape[1] == 0 or r < 0 or r > x.shape[1]:
            return False
        if not np.all(np.isfinite(x)):
            return False
        v = np.asarray(solution, dtype=float)
        if v.shape != (r, x.shape[1]) or not np.all(np.isfinite(v)):
            return False

        if not np.allclose(v @ v.T, np.eye(r), rtol=1e-4, atol=1e-5):
            return False

        xc = x - np.mean(x, axis=0, keepdims=True)
        try:
            model = sklearn.decomposition.PCA(n_components=r)
            model.fit(xc)
            reference = np.asarray(model.components_, dtype=float)
        except Exception:
            _, singular, vt = np.linalg.svd(xc, full_matrices=False)
            reference = np.asarray(vt[:r], dtype=float)

        if reference.shape != v.shape:
            return False
        candidate_obj = float(np.sum((v @ xc.T) ** 2))
        reference_obj = float(np.sum((reference @ xc.T) ** 2))
        if abs(candidate_obj - reference_obj) > 1e-5 + 1e-4 * abs(reference_obj):
            return False

        if r > 0:
            projection = v @ reference.T @ reference
            residual = float(np.linalg.norm(v - projection, ord="fro"))
            if residual > 1e-4 + 1e-5 * np.sqrt(r):
                return False
        return True
    except Exception:
        return False

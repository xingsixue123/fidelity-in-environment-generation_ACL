import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['n_components'])
        if np.asarray(solution).dtype.kind not in 'biuf':
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (k, X.shape[1]) or not np.isfinite(V).all():
            return False
        if not np.allclose(V @ V.T, np.eye(k), atol=1e-6):
            return False
        X = X - X.mean(axis=0)
        gram = X.T @ X
        vals = np.linalg.eigvalsh(gram)
        optimum = np.maximum(vals[-k:], 0).sum()
        energy = np.trace(V @ gram @ V.T)
        return bool(energy >= optimum - 1e-4 * max(1, optimum))
    except Exception:
        return False

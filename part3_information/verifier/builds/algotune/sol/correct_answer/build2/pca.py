import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem['X'], dtype=float)
        k = int(problem['n_components'])
        v = np.asarray(solution, dtype=float)
        if v.shape != (k, x.shape[1]) or not np.isfinite(v).all():
            return False
        if not np.allclose(v @ v.T, np.eye(k), atol=1e-6, rtol=0):
            return False
        xc = x - x.mean(axis=0)
        spectrum = np.linalg.eigvalsh(xc.T @ xc)
        optimum = np.sort(spectrum)[-k:].sum()
        captured = np.linalg.norm(xc @ v.T) ** 2
        return bool(captured >= optimum - 1e-6 * max(1, optimum))
    except BaseException:
        return False

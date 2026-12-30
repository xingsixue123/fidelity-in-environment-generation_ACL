import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != A.shape or not np.isfinite(X).all() or not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        if np.linalg.eigvalsh((X + X.T) / 2).min() < -1e-5:
            return False
        vals, vecs = np.linalg.eigh(A)
        ref = (vecs * np.maximum(vals, 0)) @ vecs.T
        cost = np.linalg.norm(A-X)**2
        optimum = np.linalg.norm(A-ref)**2
        return cost <= optimum * (1+1e-5) + 1e-12
    except Exception:
        return False

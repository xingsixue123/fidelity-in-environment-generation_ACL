import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['n_components'])
        V = np.asarray(solution, dtype=float)
        d = X.shape[1]
        if V.shape != (k, d) or not np.isfinite(V).all():
            return False
        if np.linalg.norm(V @ V.T - np.eye(k), ord=np.inf) > 1e-5:
            return False
        C = X - X.mean(axis=0)
        gram = C.T @ C
        vals = np.linalg.eigvalsh(gram)[::-1][:k]
        row_vals = np.einsum('ij,jk,ik->i', V, gram, V)
        return bool(np.allclose(row_vals, vals, rtol=2e-4, atol=1e-5 * max(1.0, vals[0])))
    except Exception:
        return False

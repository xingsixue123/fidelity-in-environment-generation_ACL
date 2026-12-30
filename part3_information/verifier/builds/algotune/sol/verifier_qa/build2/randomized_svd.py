import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n, m = A.shape
        k = int(problem['n_components'])
        U, S, V = (np.asarray(solution[x], dtype=float) for x in ('U', 'S', 'V'))
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k) or not all(np.isfinite(x).all() for x in (U,S,V)):
            return False
        if np.any(S < 0) or np.any(np.diff(S) > 0):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=0, atol=1e-5) or not np.allclose(V.T @ V, np.eye(k), rtol=0, atol=1e-5):
            return False
        factor = {'ill_conditioned': 2, 'sparse': 1.5, 'low_rank': .8}.get(problem.get('matrix_type'), 1)
        tol = min(.9, .5 * factor * (1+max(n,m)/2000) * (1+2*(1-k/min(n,m))))
        return np.linalg.norm(A - (U*S) @ V.T) / max(1, np.linalg.norm(A)) <= tol
    except Exception:
        return False

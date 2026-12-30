import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2:
            return False
        n, m = A.shape
        k = int(problem['n_components'])
        if k <= 0 or k > min(n, m):
            return False
        if not np.all(np.isfinite(A)):
            return False
        matrix_type = str(problem.get('matrix_type', 'low_rank'))

        if not isinstance(solution, dict):
            return False
        for key in ('U', 'S', 'V'):
            if key not in solution:
                return False
        U = np.asarray(solution['U'], dtype=float)
        S = np.asarray(solution['S'], dtype=float)
        V = np.asarray(solution['V'], dtype=float)
        if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
            return False

        # Orthonormal columns.
        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-5:
            return False
        if np.max(np.abs(V.T @ V - np.eye(k))) > 1e-5:
            return False

        # Singular values: non-negative, non-increasing (ties allowed).
        if np.any(S < 0.0):
            return False
        if np.any(S[1:] > S[:-1]):
            return False

        residual = A - (U * S.reshape(1, k)) @ V.T
        a_norm = max(1.0, float(np.linalg.norm(A, 'fro')))
        error = float(np.linalg.norm(residual, 'fro')) / a_norm

        factor = 1.0
        if matrix_type == 'ill_conditioned':
            factor = 2.0
        elif matrix_type == 'sparse':
            factor = 1.5
        elif matrix_type == 'low_rank':
            factor = 0.8

        tol = (
            0.5
            * factor
            * (1.0 + max(n, m) / 2000.0)
            * (1.0 + 2.0 * (1.0 - k / float(min(n, m))))
        )
        tol = min(tol, 0.9)
        return error <= tol
    except Exception:
        return False

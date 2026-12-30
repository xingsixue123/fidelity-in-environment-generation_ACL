import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        G = np.asarray(solution["solution"], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or B.shape != (n, n) or G.shape != (n, n):
            return False
        if not all(np.all(np.isfinite(M)) for M in (A, B, G)):
            return False
        if not np.allclose(G.T @ G, np.eye(n), rtol=2e-6, atol=2e-7):
            return False
        singular_values = np.linalg.svd(B @ A.T, compute_uv=False)
        optimal = float(np.sum(A * A) + np.sum(B * B) - 2.0 * np.sum(singular_values))
        actual = float(np.linalg.norm(G @ A - B) ** 2)
        return bool(actual <= optimal + 2e-6 * max(1.0, abs(optimal), np.sum(A * A) + np.sum(B * B)))
    except Exception:
        return False

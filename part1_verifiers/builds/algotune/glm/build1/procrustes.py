import numpy as np

from _validator_utils import finite_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("solution",)):
            return False
        A = finite_array(problem["A"])
        B = finite_array(problem["B"])
        G = finite_array(solution["solution"])
        if A is None or B is None or G is None or A.ndim != 2 or A.shape != B.shape or G.shape != A.shape:
            return False
        n = A.shape[0]
        if G.shape != (n, n):
            return False
        if not np.allclose(G.T @ G, np.eye(n), atol=1e-5, rtol=1e-5):
            return False
        singular_values = np.linalg.svd(B @ A.T, compute_uv=False)
        optimal = float(np.linalg.norm(A) ** 2 + np.linalg.norm(B) ** 2 - 2.0 * np.sum(singular_values))
        submitted = float(np.linalg.norm(G @ A - B) ** 2)
        return submitted <= optimal + 1e-5 * max(1.0, optimal)
    except Exception:
        return False


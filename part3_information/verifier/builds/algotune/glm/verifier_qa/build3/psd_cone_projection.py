import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        matrix = np.asarray(problem["A"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        answer = np.asarray(solution["X"], dtype=float)
        if answer.shape != matrix.shape or not np.all(np.isfinite(answer)):
            return False
        if not np.allclose(answer, answer.T, rtol=1e-6, atol=1e-8):
            return False
        eigenvalues = np.linalg.eigvalsh((answer + answer.T) / 2)
        if np.min(eigenvalues) < -1e-5:
            return False
        centered_eigenvalues = np.linalg.eigvalsh(matrix)
        expected = float(np.sum(centered_eigenvalues ** 2))
        objective = float(np.sum((matrix - answer) ** 2))
        return objective <= expected + 1e-5 * (1.0 + abs(expected))
    except Exception:
        return False

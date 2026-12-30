import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution["QR"], dict):
            return False
        factors = solution["QR"]
        if np.iscomplexobj(factors["Q"]) or np.iscomplexobj(factors["R"]):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        q = np.asarray(factors["Q"], dtype=float)
        r = np.asarray(factors["R"], dtype=float)
        if matrix.ndim != 2:
            return False
        rows, columns = matrix.shape
        rank = min(rows, columns)
        if q.shape != (rows, rank) or r.shape != (rank, columns):
            return False
        if not np.all(np.isfinite(q)) or not np.all(np.isfinite(r)):
            return False
        if not np.allclose(r, np.triu(r), rtol=0.0, atol=1e-9):
            return False
        if np.max(np.abs(q.T @ q - np.eye(rank)), initial=0.0) > 1e-6:
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        return bool(np.allclose(matrix, q @ r, rtol=1e-6, atol=1e-7 * scale))
    except Exception:
        return False

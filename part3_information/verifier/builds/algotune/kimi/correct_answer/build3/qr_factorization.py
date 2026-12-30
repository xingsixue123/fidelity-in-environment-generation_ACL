import numpy as np


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        factors = solution["QR"]
        q_matrix = _as_real(factors["Q"])
        r_matrix = _as_real(factors["R"])
        if matrix.ndim != 2:
            return False
        rows, columns = matrix.shape
        rank = min(rows, columns)
        if q_matrix.shape != (rows, rank) or r_matrix.shape != (rank, columns):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, q_matrix, r_matrix)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        orthogonality = np.linalg.norm(q_matrix.T @ q_matrix - np.eye(rank), ord="fro")
        reconstruction = np.linalg.norm(matrix - q_matrix @ r_matrix, ord="fro")
        triangular = np.all(np.abs(np.tril(r_matrix, -1)) <= 1e-9 * scale)
        return bool(triangular and orthogonality <= 1e-8 * max(1.0, np.sqrt(rank)) and reconstruction <= 1e-8 * scale)
    except Exception:
        return False

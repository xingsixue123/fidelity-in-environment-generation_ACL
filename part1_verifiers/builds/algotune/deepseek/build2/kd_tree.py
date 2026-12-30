import faiss
import numpy as np


def _integer_matrix(value, shape):
    arr = np.asarray(value)
    if arr.shape != shape or arr.dtype.kind not in "iuf":
        return None
    af = arr.astype(float)
    if not np.all(np.isfinite(af)):
        return None
    out = np.rint(af).astype(np.int64)
    if not np.allclose(af, out, rtol=0.0, atol=1e-8):
        return None
    return out


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=np.float32)
        queries = np.asarray(problem["queries"], dtype=np.float32)
        k = int(problem["k"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if len(points) == 0 or k < 0:
            return False
        nq = len(queries)
        if k > len(points):
            k = len(points)

        indices = _integer_matrix(solution.get("indices"), (nq, k))
        if indices is None:
            return False
        if np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        for row in indices:
            if len(np.unique(row)) != len(row):
                return False

        distances = np.asarray(solution.get("distances"), dtype=float)
        if distances.shape != (nq, k) or not np.all(np.isfinite(distances)):
            return False
        if np.any(distances < -1e-8):
            return False

        point_rows = points[indices.astype(np.int64)]
        diff = point_rows.astype(np.float64) - queries.astype(np.float64)[:, None, :]
        squared = np.sum(diff * diff, axis=2)
        euclidean = np.sqrt(squared)
        sq_ok = np.allclose(distances, squared, rtol=5e-5, atol=2e-6)
        eu_ok = np.allclose(distances, euclidean, rtol=5e-5, atol=2e-6)
        if not (sq_ok or eu_ok):
            return False

        ordered_scale = np.maximum(1.0, np.max(np.abs(distances), axis=1, initial=0.0))
        if k > 1 and np.any(distances[:, :-1] > distances[:, 1:] + 5e-6 * ordered_scale[:, None]):
            return False

        if k == 0:
            return True
        index = faiss.IndexFlatL2(points.shape[1])
        index.add(points)
        reference_sq, _ = index.search(queries, k)
        threshold = reference_sq[:, -1:].astype(np.float64)
        tol = 5e-5 * np.maximum(1.0, np.abs(threshold)) + 2e-6
        return bool(np.all(squared <= threshold + tol))
    except Exception:
        return False

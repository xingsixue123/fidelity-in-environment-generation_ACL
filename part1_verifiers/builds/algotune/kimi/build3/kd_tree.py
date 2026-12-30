import faiss
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        count = int(problem["k"])
        indices = np.asarray(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        expected_shape = (len(queries), count)
        if indices.shape != expected_shape or distances.shape != expected_shape or indices.dtype.kind not in "iu":
            return False
        if not np.all(np.isfinite(distances)) or np.any(distances < 0):
            return False
        indices = indices.astype(int)
        index = faiss.IndexIDMap(faiss.IndexFlatL2(points.shape[1]))
        index.add_with_ids(points.astype(np.float32), np.arange(len(points)))
        reference_distances, _ = index.search(queries.astype(np.float32), count)
        squared_ok = True
        euclidean_ok = True
        for row, query in enumerate(queries):
            selected = indices[row]
            if len(set(selected.tolist())) != count or np.any(selected < 0) or np.any(selected >= len(points)):
                return False
            selected_difference = points[selected] - query
            selected_squared = np.einsum("ij,ij->i", selected_difference, selected_difference)
            scale = max(1.0, float(np.max(selected_squared, initial=0.0)))
            if np.any(np.diff(selected_squared) < -2e-7 * scale):
                return False
            kth = float(reference_distances[row, -1])
            if np.any(selected_squared > kth + max(2e-6, 2e-6 * kth)):
                return False
            reported = distances[row]
            if np.any(np.diff(reported) < -5e-7 * max(1.0, float(np.max(reported, initial=0.0)))):
                return False
            squared_ok = squared_ok and np.allclose(reported, selected_squared, rtol=2e-5, atol=5e-7)
            euclidean_ok = euclidean_ok and np.allclose(reported, np.sqrt(selected_squared), rtol=2e-5, atol=5e-7)
            if not squared_ok and not euclidean_ok:
                return False
        return bool(squared_ok or euclidean_ok)
    except Exception:
        return False

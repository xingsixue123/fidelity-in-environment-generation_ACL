import numbers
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
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        indices_raw = solution["indices"]
        distances = _as_real(solution["distances"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)):
            return False
        index_array = np.asarray(indices_raw, dtype=object)
        if index_array.shape != (len(queries), k) or distances.shape != (len(queries), k):
            return False
        if not np.all(np.isfinite(distances)) or np.any(distances < 0.0):
            return False
        for query_index, query in enumerate(queries):
            selected = []
            for value in index_array[query_index]:
                if not isinstance(value, numbers.Integral) or isinstance(value, (bool, np.bool_)):
                    return False
                selected.append(int(value))
            if len(set(selected)) != k or any(index < 0 or index >= len(points) for index in selected):
                return False
            delta = points - query
            true_distances = np.einsum("ij,ij->i", delta, delta)
            kth = float(np.partition(true_distances, k - 1)[k - 1])
            chosen_distances = true_distances[np.asarray(selected, dtype=int)]
            scale = max(1.0, kth)
            if np.any(chosen_distances > kth + 1e-6 * scale):
                return False
            reported = distances[query_index]
            if np.any(np.diff(reported) < -1e-6 * max(1.0, float(reported[-1]))):
                return False
            if not np.allclose(reported, chosen_distances, rtol=2e-5, atol=3e-7 * scale):
                return False
        return True
    except Exception:
        return False

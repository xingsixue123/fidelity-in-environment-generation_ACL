"""Check every distance and the exact reachability mask."""
import numbers
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


def is_solution(problem, solution) -> bool:
    try:
        if np.ma.isMaskedArray(solution['distance_matrix']) and np.any(np.ma.getmaskarray(solution['distance_matrix'])):
            return False
        raw = np.asarray(solution['distance_matrix'])
        shape = tuple(problem['shape'])
        if raw.shape != shape:
            return False
        if raw.dtype.kind == 'O':
            values = []
            for value in raw.flat:
                if value is None:
                    values.append(np.inf)
                elif isinstance(value, numbers.Real) and not isinstance(value, (bool, np.bool_)):
                    converted = float(value)
                    if np.isfinite(value) and not np.isfinite(converted):
                        return False
                    values.append(converted)
                else:
                    return False
            distances = np.asarray(values).reshape(shape)
        elif raw.dtype.kind in 'iuf':
            with np.errstate(over='raise', invalid='raise'):
                distances = raw.astype(float)
        else:
            return False
        if np.isnan(distances).any() or np.isneginf(distances).any() or np.any(distances < 0):
            return False
        graph = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=shape)
        expected = dijkstra(graph, directed=False)
        if not np.array_equal(np.isposinf(distances), np.isposinf(expected)):
            return False
        reachable = np.isfinite(expected)
        return bool(np.allclose(distances[reachable], expected[reachable], rtol=1e-7, atol=1e-8))
    except Exception:
        return False

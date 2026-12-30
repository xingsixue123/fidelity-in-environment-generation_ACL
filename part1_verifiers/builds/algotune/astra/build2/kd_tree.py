"""Validate true Euclidean distances and distinct nearest-neighbor indices."""
import numpy as np
from scipy.spatial import cKDTree



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        queries = np.asarray(problem['queries'], dtype=float)
        k = problem['k']
        shape = (len(queries), k)
        indices = _numeric(solution['indices'])
        distances = _numeric(solution['distances'])
        for a in (indices, distances):
            if a.shape != shape or a.dtype.kind not in 'iuf' or not np.isfinite(a).all():
                return False
        if np.any(indices != np.floor(indices)) or np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        indices = indices.astype(np.intp)
        distances = distances.astype(float)
        if np.any(distances < 0) or np.any(np.diff(np.sort(indices, axis=1), axis=1) == 0):
            return False
        actual = np.linalg.norm(points[indices] - queries[:, None, :], axis=2)
        if not np.allclose(distances, actual, rtol=2e-6, atol=2e-7):
            return False
        expected, _ = cKDTree(points).query(queries, k=list(range(1, k+1)), workers=1)
        # Rankwise distances check ordering and completeness, while allowing ties.
        return bool(np.allclose(actual, expected, rtol=2e-6, atol=2e-7))
    except Exception:
        return False

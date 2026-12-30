"""Check the complete strict convex hull, with cyclic starting-point freedom."""
import numpy as np
from scipy.spatial import ConvexHull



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
        indices = _numeric(solution['hull_vertices'])
        if indices.ndim != 1 or indices.dtype.kind not in 'iuf' or not np.isfinite(indices).all():
            return False
        if np.any(indices != np.floor(indices)) or np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        indices = indices.astype(np.intp)
        if len(np.unique(indices)) != len(indices):
            return False
        submitted = _numeric(solution['hull_points'])
        if submitted.shape != (len(indices), 2) or submitted.dtype.kind not in 'iuf' or not np.isfinite(submitted).all():
            return False
        if not np.allclose(submitted, points[indices], rtol=1e-7, atol=1e-8):
            return False
        expected = ConvexHull(points).vertices
        if len(indices) != len(expected):
            return False
        # Compare coordinates so duplicate input points can have interchangeable indices.
        actual = points[indices]
        target = points[expected]
        starts = np.flatnonzero(np.all(actual == target[0], axis=1))
        return bool(len(starts) == 1 and np.array_equal(np.roll(actual, -int(starts[0]), axis=0), target))
    except Exception:
        return False

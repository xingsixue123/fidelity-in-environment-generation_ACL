"""Validate orthogonality and the optimal trace, allowing all minimizers."""
import numpy as np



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
        a, b = (np.asarray(problem[key], dtype=float) for key in ('A', 'B'))
        g = _numeric(solution['solution'])
        n = len(a)
        if g.shape != (n, n) or g.dtype.kind not in 'iuf' or not np.isfinite(g).all():
            return False
        g = g.astype(float)
        if not np.allclose(g.T @ g, np.eye(n), rtol=0, atol=1e-6):
            return False
        cross = b @ a.T
        optimum = np.linalg.svd(cross, compute_uv=False).sum()
        achieved = np.sum(g * cross)
        return bool(np.isfinite(achieved) and abs(achieved - optimum) <= 1e-8 + 1e-6 * abs(optimum))
    except Exception:
        return False

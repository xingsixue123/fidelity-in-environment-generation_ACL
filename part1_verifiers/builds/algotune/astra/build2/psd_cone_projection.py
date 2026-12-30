"""Check the explicitly specified eigenvalue-clipping projection."""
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
        a = np.asarray(problem['A'], dtype=float)
        x = _numeric(solution['X'])
        if x.shape != a.shape or x.dtype.kind not in 'iuf' or not np.isfinite(x).all():
            return False
        x = x.astype(float)
        scale = max(1.0, np.linalg.norm(a))
        if np.linalg.norm(x - x.T) > 1e-8 * scale:
            return False
        w, v = np.linalg.eigh(a)
        expected = (v * np.maximum(w, 0)) @ v.T
        error = np.linalg.norm(x - expected)
        return bool(np.isfinite(error) and error <= 1e-6 * max(1.0, np.linalg.norm(expected)))
    except Exception:
        return False

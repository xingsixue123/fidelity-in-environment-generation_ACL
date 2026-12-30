"""Validate a complete, ordered real symmetric eigendecomposition."""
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

def _real(value, shape):
    a = _numeric(value)
    if a.shape != shape or a.dtype.kind not in 'iuf' or not np.isfinite(a).all():
        raise ValueError('Expected a finite real array of the specified shape')
    return a.astype(float)


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem, dtype=float)
        n = len(a)
        if not isinstance(solution, (tuple, list, np.ndarray)) or len(solution) != 2:
            return False
        w = _real(solution[0], (n,))
        v = _real(solution[1], (n, n))  # Eigenvectors are rows, as specified.
        if np.any(np.diff(w) > 1e-8 + 1e-7 * np.max(np.abs(w))):
            return False
        if not np.allclose(v @ v.T, np.eye(n), rtol=0, atol=1e-6):
            return False
        residual = np.linalg.norm(v @ a - w[:, None] * v, axis=1)
        scale = np.linalg.norm(a, ord='fro')
        return bool(np.isfinite(residual).all() and np.all(residual <= 1e-8 + 1e-6 * scale))
    except Exception:
        return False

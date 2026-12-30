"""Validate the factorization and the defining constraints on both factors."""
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
        raise ValueError
    return a.astype(float)


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=float)
        m, n = a.shape
        factors = solution['QR']
        q0 = _numeric(factors['Q'])
        if q0.ndim != 2 or q0.shape[0] != m:
            return False
        k = q0.shape[1]
        if not min(m, n) <= k <= m:
            return False
        q = _real(q0, (m, k))
        r = _real(factors['R'], (k, n))
        if not np.allclose(q.T @ q, np.eye(k), rtol=0, atol=1e-6):
            return False
        scale = max(1.0, np.linalg.norm(a))
        if np.linalg.norm(np.tril(r, -1)) > 1e-8 * scale:
            return False
        error = np.linalg.norm(q @ r - a)
        return bool(np.isfinite(error) and error <= 1e-6 * scale)
    except Exception:
        return False

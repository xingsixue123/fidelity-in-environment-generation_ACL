"""Check the optimal centered principal subspace, not a particular basis."""
import numpy as np
from scipy.linalg import eigh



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
        x = np.asarray(problem['X'], dtype=float)
        k = problem['n_components']
        v = _numeric(solution)
        if v.shape != (k, x.shape[1]) or v.dtype.kind not in 'iuf' or not np.isfinite(v).all():
            return False
        v = v.astype(float)
        if not np.allclose(v @ v.T, np.eye(k), rtol=0, atol=1e-6):
            return False
        x = x - x.mean(axis=0)
        covariance = x.T @ x
        d = covariance.shape[0]
        optimum = np.maximum(eigh(covariance, eigvals_only=True, subset_by_index=(d-k, d-1)), 0).sum()
        captured = np.sum((x @ v.T) ** 2)
        return bool(np.isfinite(captured) and abs(captured - optimum) <= 1e-8 + 1e-6 * optimum)
    except Exception:
        return False

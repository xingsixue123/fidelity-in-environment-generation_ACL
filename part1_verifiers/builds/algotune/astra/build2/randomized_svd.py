"""Validate orthonormal factors, singular triplets, and approximation quality."""
import numpy as np
from sklearn.utils.extmath import randomized_svd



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
        n, m = a.shape
        k = problem['n_components']
        u = _real(solution['U'], (n, k))
        s = _real(solution['S'], (k,))
        v = _real(solution['V'], (m, k))
        if np.any(s < 0) or np.any(np.diff(s) > 1e-8 + 1e-7 * max(1.0, s.max())):
            return False
        if not np.allclose(u.T @ u, np.eye(k), rtol=0, atol=1e-6):
            return False
        if not np.allclose(v.T @ v, np.eye(k), rtol=0, atol=1e-6):
            return False
        iterations = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
        ur, sr, vrt = randomized_svd(a, n_components=k, n_iter=iterations, random_state=42)
        norm_a = np.linalg.norm(a)
        # An exact/better decomposition may exceed underestimated reference values.
        if np.any(s < .99 * sr - (1e-8 + 1e-6 * norm_a)):
            return False
        if not np.allclose(u.T @ a @ v, np.diag(s), rtol=1e-6, atol=1e-8 + 1e-6 * norm_a):
            return False
        error = np.linalg.norm(a - (u*s) @ v.T)
        baseline = np.linalg.norm(a - (ur*sr) @ vrt)
        if not np.isfinite(error) or error > 1.01 * baseline + 1e-8 + 1e-6 * norm_a:
            return False
        # Both equations matter: reconstruction alone can hide arbitrary small components.
        reference_residual = np.hypot(np.linalg.norm(a @ vrt.T - ur*sr),
                                     np.linalg.norm(a.T @ ur - vrt.T*sr))
        residual_limit = max(2 * reference_residual, 1e-3 * norm_a)
        for residual in (a @ v - u*s, a.T @ u - v*s):
            error = np.linalg.norm(residual)
            if not np.isfinite(error) or error > residual_limit + 1e-8 + 2e-6 * norm_a:
                return False
        return True
    except Exception:
        return False

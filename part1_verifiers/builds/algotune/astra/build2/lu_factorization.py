"""Validate A=P L U, including permutation and triangular structure."""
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
    a = _numeric(value, allow_bool=True)
    if a.shape != shape or a.dtype.kind not in 'biuf' or not np.isfinite(a).all():
        raise ValueError
    return a.astype(float)


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=float)
        n = len(a)
        f = solution['LU']
        p, l, u = (_real(f[key], (n, n)) for key in ('P', 'L', 'U'))
        pr = np.rint(p)
        if not np.allclose(p, pr, rtol=0, atol=1e-8):
            return False
        if not (np.all((pr == 0) | (pr == 1)) and np.all(pr.sum(0) == 1) and np.all(pr.sum(1) == 1)):
            return False
        if not np.allclose(np.diag(l), 1, rtol=0, atol=1e-7):
            return False
        if np.any(np.abs(np.triu(l, 1)) > 1e-8) or np.any(np.abs(np.tril(u, -1)) > 1e-8):
            return False
        error = np.linalg.norm(p @ l @ u - a)
        return bool(np.isfinite(error) and error <= 1e-6 * max(1.0, np.linalg.norm(a)))
    except Exception:
        return False

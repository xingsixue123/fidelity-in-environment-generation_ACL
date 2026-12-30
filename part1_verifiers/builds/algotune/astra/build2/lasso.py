"""A primal-dual certificate for the stated Lasso objective (no intercept)."""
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
        x = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        n, d = x.shape
        w = _numeric(solution)
        if w.shape != (d,) or w.dtype.kind not in 'iuf' or not np.isfinite(w).all():
            return False
        w = w.astype(float)
        residual = y - x @ w
        alpha = 0.1
        primal = residual @ residual / (2*n) + alpha * np.abs(w).sum()
        theta = residual / n
        dual_norm = np.max(np.abs(x.T @ theta))
        theta = theta * min(1.0, alpha / dual_norm) if dual_norm > 0 else theta
        dual = y @ theta - n * (theta @ theta) / 2
        # sklearn's default convergence tolerance is 1e-4 * ||y||^2/n.
        tolerance = 1e-8 + 1.1e-4 * (y @ y) / n
        return bool(np.isfinite(primal) and np.isfinite(dual) and -1e-8 <= primal - dual <= tolerance)
    except Exception:
        return False

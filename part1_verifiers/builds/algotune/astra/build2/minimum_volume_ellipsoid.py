"""Validate an SPD enclosing ellipsoid and its minimum log-volume."""
import cvxpy as cp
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
        points = np.asarray(problem['points'], dtype=float)
        n, d = points.shape
        x = _real(solution['ellipsoid']['X'], (d, d))
        y = _real(solution['ellipsoid']['Y'], (d,))
        reported = float(_real(solution['objective_value'], ()))
        if not np.allclose(x, x.T, rtol=1e-7, atol=1e-8):
            return False
        symmetric = (x + x.T) / 2
        eigenvalues = np.linalg.eigvalsh(symmetric)
        if np.any(eigenvalues <= 0):
            return False
        radii = np.linalg.norm(points @ x.T + y, axis=1)
        if not np.isfinite(radii).all() or np.any(radii > 1 + 2e-6):
            return False
        achieved = -np.log(eigenvalues).sum()
        if abs(reported - achieved) > 1e-7 + 1e-6 * abs(achieved):
            return False
        xx = cp.Variable((d, d), symmetric=True)
        yy = cp.Variable(d)
        model = cp.Problem(cp.Minimize(-cp.log_det(xx)), [cp.norm(points @ xx + yy, axis=1) <= 1])
        model.solve(solver=cp.CLARABEL, verbose=False)
        return bool(model.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE)
                    and np.isfinite(model.value) and abs(achieved - model.value) <= 1e-5 * (1 + abs(model.value)))
    except Exception:
        return False

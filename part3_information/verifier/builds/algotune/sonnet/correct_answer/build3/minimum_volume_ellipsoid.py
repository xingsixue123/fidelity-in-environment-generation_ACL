"""Validator for minimum_volume_ellipsoid.

X must be symmetric positive definite, (X, Y) must satisfy |X a_i + Y| <= 1 for every point (tolerance 1e-5 on the max
norm), objective_value must equal -logdet X, and -logdet X (plus d*log(max-norm) to charge any constraint violation, i.e.
the objective of the rescaled strictly feasible ellipsoid) must be within 1e-5*max(1,|f*|) of the optimal value f*
computed with CVXPY/Clarabel (the reference formulation)."""
import hashlib
import numpy as np

_CACHE = {}


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _optimal_value(P):
    import cvxpy as cp
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), [cp.norm(P @ X + Y[None, :], axis=1) <= 1])
    prob.solve(solver=cp.CLARABEL)
    if prob.status not in ('optimal', 'optimal_inaccurate') or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        P = _real_array(problem['points'])
        if P is None or P.ndim != 2:
            return False
        n, d = P.shape
        if not isinstance(solution, dict) or 'objective_value' not in solution or 'ellipsoid' not in solution:
            return False
        el = solution['ellipsoid']
        if not isinstance(el, dict) or 'X' not in el or 'Y' not in el:
            return False
        X = _real_array(el['X'])
        Y = _real_array(el['Y'])
        if X is None or Y is None or X.shape != (d, d) or Y.shape != (d,):
            return False
        ov = np.asarray(solution['objective_value'])
        if ov.dtype.kind not in 'iuf' or ov.size != 1:
            return False
        ov = float(ov.reshape(-1)[0])
        if not np.isfinite(ov):
            return False
        sx = max(1.0, float(np.max(np.abs(X))))
        if np.max(np.abs(X - X.T)) > 1e-6 * sx:
            return False
        Xs = 0.5 * (X + X.T)
        ev = np.linalg.eigvalsh(Xs)
        if ev[0] <= 1e-12 * max(1.0, ev[-1]):
            return False
        obj = -float(np.sum(np.log(ev)))
        if abs(ov - obj) > 1e-5 * max(1.0, abs(obj)):
            return False
        m = float(np.max(np.linalg.norm(P @ Xs + Y[None, :], axis=1)))
        if m > 1.0 + 1e-5:
            return False
        pen = obj + d * np.log(max(m, 1.0))
        key = hashlib.sha1(P.tobytes() + str(P.shape).encode()).hexdigest()
        if key not in _CACHE:
            if len(_CACHE) > 64:
                _CACHE.clear()
            _CACHE[key] = _optimal_value(P)
        fstar = _CACHE[key]
        if fstar is None:
            return False
        return bool(pen <= fstar + 1e-5 * max(1.0, abs(fstar)))
    except Exception:
        return False

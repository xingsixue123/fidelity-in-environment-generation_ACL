"""Validator for the ode_stiff_robertson task (numpy + scipy).

Final state y(t1) is checked elementwise, |y - ref| <= atol + rtol |ref|, against BOTH a Radau reference (rtol 1e-11,
atol 1e-9, as in the task) and an independent BDF reference (rtol 5e-10, atol 1e-9, analytic Jacobian).
If the two references agree (rtol 5e-6, atol 5e-9) the tolerances are rtol 3e-6 / atol 3e-9, otherwise 1e-5 / 1e-8.
Also every component >= -1e-10 and sum(y) equals sum(y0) within 5e-6.  A failed reference rejects.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _references(problem):
    from scipy.integrate import solve_ivp
    y0 = np.array(problem['y0'], dtype=np.float64)
    t0, t1 = float(problem['t0']), float(problem['t1'])
    k1, k2, k3 = [float(v) for v in problem['k']]

    def rober(t, y):
        y1, y2, y3 = y
        return np.array([-k1 * y1 + k3 * y2 * y3,
                         k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3,
                         k2 * y2 ** 2])

    def jac(t, y):
        y1, y2, y3 = y
        return np.array([[-k1, k3 * y3, k3 * y2],
                         [k1, -2 * k2 * y2 - k3 * y3, -k3 * y2],
                         [0.0, 2 * k2 * y2, 0.0]])

    s1 = solve_ivp(rober, [t0, t1], y0, method='Radau', rtol=1e-11, atol=1e-9)
    s2 = solve_ivp(rober, [t0, t1], y0, method='BDF', rtol=5e-10, atol=1e-9, jac=jac)
    if not (s1.success and s2.success):
        return None
    return np.asarray(s1.y[:, -1], dtype=np.float64), np.asarray(s2.y[:, -1], dtype=np.float64)


def _check(problem, solution):
    y0 = np.array(problem['y0'], dtype=np.float64)
    if not _seq(solution):
        return False
    a = np.asarray(solution)
    if a.dtype.kind not in 'fiu':
        return False
    a = a.astype(np.float64)
    if a.shape != y0.shape or not np.all(np.isfinite(a)):
        return False
    if np.any(a < -1e-10) or abs(float(np.sum(a)) - float(np.sum(y0))) > 5e-6:
        return False
    try:
        refs = _references(problem)
    except Exception:
        refs = None
    if refs is None:
        return False
    r1, r2 = refs
    if not (np.all(np.isfinite(r1)) and np.all(np.isfinite(r2))) or r1.shape != a.shape or r2.shape != a.shape:
        return False
    agree = bool(np.all(np.abs(r1 - r2) <= 5e-9 + 5e-6 * np.abs(r2)))
    rtol, atol = (3e-6, 3e-9) if agree else (1e-5, 1e-8)
    for r in (r1, r2):
        if np.any(np.abs(a - r) > atol + rtol * np.abs(r)):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False

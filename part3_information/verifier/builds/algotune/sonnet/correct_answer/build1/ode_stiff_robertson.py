"""Validator for ode_stiff_robertson.

solution = [y1(t1), y2(t1), y3(t1)].  The true state is recomputed with an implicit Radau IIA integrator (analytic
Jacobian, rtol = 1e-9, atol = 1e-13; its error is < 1e-10 relative on every component, the benchmark's own
reference Radau(rtol 1e-11, atol 1e-9) is within ~1e-9).  Accepted iff the answer has 3 finite components and
|value - truth| <= 1e-5 * |truth| + 1e-9 for each of them (the absolute floor equals the absolute tolerance of the
benchmark's reference integrator; y2 is only ~1e-6 .. 1e-5 in size).
"""
import numpy as np


def _truth(problem):
    from scipy.integrate import solve_ivp
    k1, k2, k3 = [float(v) for v in problem["k"]]
    y0 = [float(v) for v in problem["y0"]]
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    if t1 == t0:
        return np.array(y0)

    def f(t, y):
        return [-k1 * y[0] + k3 * y[1] * y[2],
                k1 * y[0] - k2 * y[1] ** 2 - k3 * y[1] * y[2],
                k2 * y[1] ** 2]

    def jac(t, y):
        return [[-k1, k3 * y[2], k3 * y[1]],
                [k1, -2 * k2 * y[1] - k3 * y[2], -k3 * y[1]],
                [0.0, 2 * k2 * y[1], 0.0]]

    last = None
    for method, rtol, atol in (("Radau", 1e-9, 1e-13), ("BDF", 1e-10, 1e-14), ("LSODA", 1e-10, 1e-14)):
        try:
            sol = solve_ivp(f, (t0, t1), y0, method=method, rtol=rtol, atol=atol, jac=jac)
        except Exception as e:  # pragma: no cover
            last = e
            continue
        if sol.success and np.all(np.isfinite(sol.y[:, -1])):
            return sol.y[:, -1]
    raise RuntimeError("reference integration failed: %r" % (last,))


def _is_solution(problem, solution):
    try:
        v = np.asarray(solution)
        if v.dtype.kind not in "biuf" or v.shape != (3,):
            return False
        v = v.astype(float)
        if not np.all(np.isfinite(v)):
            return False
        t = _truth(problem)
        return bool(np.all(np.abs(v - t) <= 1e-5 * np.abs(t) + 1e-9))
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False

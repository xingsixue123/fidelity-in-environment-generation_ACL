"""Validator for ode_lotkavolterra.

solution = [x(t1), y(t1)].  The true state at t1 is recomputed with an accurate integrator (DOP853,
rtol = atol = 1e-12; error ~1e-10 even for t1 = 1000, whereas the benchmark's own reference RK45 rtol 1e-10 is off
by ~1e-6 there and ~1e-4 at t1 = 1e4: the phase error of an oscillator grows with the horizon).  Accepted iff both
components are finite, strictly positive (the task requires positive populations) and
|value - truth| <= rtol * |truth| + 1e-9 per component, with rtol = 1e-5 * (1 + ((t1 - t0) / 1000)^2).
"""
import numpy as np


def _truth(problem):
    from scipy.integrate import solve_ivp
    p = problem["params"]
    a, b, dl, g = float(p["alpha"]), float(p["beta"]), float(p["delta"]), float(p["gamma"])

    def f(t, y):
        return [a * y[0] - b * y[0] * y[1], dl * y[0] * y[1] - g * y[1]]

    y0 = [float(v) for v in problem["y0"]]
    t0, t1 = float(problem["t0"]), float(problem["t1"])
    if t1 == t0:
        return np.array(y0)
    sol = solve_ivp(f, (t0, t1), y0, method="DOP853", rtol=1e-12, atol=1e-12)
    if not sol.success:
        sol = solve_ivp(f, (t0, t1), y0, method="LSODA", rtol=1e-12, atol=1e-12)
        if not sol.success:
            raise RuntimeError("reference integration failed")
    return sol.y[:, -1]


def _is_solution(problem, solution):
    try:
        v = np.asarray(solution)
        if v.dtype.kind not in "biuf" or v.shape != (2,):
            return False
        v = v.astype(float)
        if not np.all(np.isfinite(v)) or np.any(v <= 0):
            return False
        t = _truth(problem)
        T = abs(float(problem["t1"]) - float(problem["t0"]))
        rtol = 1e-5 * (1.0 + (T / 1000.0) ** 2)
        return bool(np.all(np.abs(v - t) <= rtol * np.abs(t) + 1e-9))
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

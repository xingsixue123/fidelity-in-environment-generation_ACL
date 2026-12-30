# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import numpy as np
from scipy.integrate import solve_ivp
from tasklib.base import register_task, Task
MAX_STEPS = 1000000

@register_task('ode_stiff_robertson')
class ODEStiffRobertson(Task):
    """
    Stiff Robertson chemical kinetics test problem.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray | float]:
        rng = np.random.default_rng(random_seed)
        k1 = 0.04 * rng.uniform(0.5, 2.0)
        k2 = 30000000.0 * rng.uniform(0.7, 1.5)
        k3 = 10000.0 * rng.uniform(0.8, 1.3)
        (t0, t1) = (0.0, 1.0 * n)
        y0 = np.array([1.0, 0.0, 0.0])
        return {'t0': t0, 't1': t1, 'y0': y0.tolist(), 'k': (k1, k2, k3)}

    def _solve(self, problem: dict[str, np.ndarray | float], debug=True) -> Any:
        y0 = np.array(problem['y0'])
        (t0, t1) = (float(problem['t0']), float(problem['t1']))
        k = tuple(problem['k'])

        def rober(t, y):
            (y1, y2, y3) = y
            (k1, k2, k3) = k
            f0 = -k1 * y1 + k3 * y2 * y3
            f1 = k1 * y1 - k2 * y2 ** 2 - k3 * y2 * y3
            f2 = k2 * y2 ** 2
            return np.array([f0, f1, f2])
        rtol = 1e-11
        atol = 1e-09
        method = 'Radau'
        if debug:
            t_eval = np.clip(np.exp(np.linspace(np.log(1e-06), np.log(t1), 1000)), t0, t1)
        else:
            t_eval = None
        sol = solve_ivp(rober, [t0, t1], y0, method=method, rtol=rtol, atol=atol, t_eval=t_eval, dense_output=debug)
        if not sol.success:
            logging.warning(f'Solver failed: {sol.message}')
        return sol

    def solve(self, problem: dict[str, np.ndarray | float]) -> dict[str, list[float]]:
        sol = self._solve(problem, debug=False)
        if sol.success:
            return sol.y[:, -1].tolist()
        else:
            raise RuntimeError(f'Solver failed: {sol.message}')

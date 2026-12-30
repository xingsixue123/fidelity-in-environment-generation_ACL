# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

import logging
from typing import Any
import numpy as np
from scipy.integrate import solve_ivp
from tasklib.base import register_task, Task

@register_task('ode_lotkavolterra')
class ODELotkaVolterra(Task):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> dict[str, np.ndarray | float]:
        np.random.seed(random_seed)
        alpha = 1.1 * np.random.uniform(0.8, 1.2)
        beta = 0.4 * np.random.uniform(0.8, 1.2)
        delta = 0.1 * np.random.uniform(0.8, 1.2)
        gamma = 0.4 * np.random.uniform(0.8, 1.2)
        prey_init = 10.0 * np.random.uniform(0.8, 1.2)
        predator_init = 5.0 * np.random.uniform(0.8, 1.2)
        t0 = 0.0
        t1 = 1.0 * n
        y0 = np.array([prey_init, predator_init])
        params = {'alpha': alpha, 'beta': beta, 'delta': delta, 'gamma': gamma}
        return {'t0': t0, 't1': t1, 'y0': y0.tolist(), 'params': params}

    def _solve(self, problem: dict[str, np.ndarray | float], debug=True) -> Any:
        y0 = np.array(problem['y0'])
        (t0, t1) = (problem['t0'], problem['t1'])
        params = problem['params']

        def lotka_volterra(t, y):
            (x, y) = y
            alpha = params['alpha']
            beta = params['beta']
            delta = params['delta']
            gamma = params['gamma']
            dx_dt = alpha * x - beta * x * y
            dy_dt = delta * x * y - gamma * y
            return np.array([dx_dt, dy_dt])
        rtol = 1e-10
        atol = 1e-10
        method = 'RK45'
        t_eval = np.linspace(t0, t1, 1000) if debug else None
        sol = solve_ivp(lotka_volterra, [t0, t1], y0, method=method, rtol=rtol, atol=atol, t_eval=t_eval, dense_output=debug)
        if not sol.success:
            logging.warning(f'Solver failed: {sol.message}')
        return sol

    def solve(self, problem: dict[str, np.ndarray | float]) -> dict[str, list[float]]:
        sol = self._solve(problem, debug=False)
        if sol.success:
            return sol.y[:, -1].tolist()
        else:
            raise RuntimeError(f'Solver failed: {sol.message}')

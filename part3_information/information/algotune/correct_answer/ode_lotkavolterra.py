import numpy as np
from scipy.integrate import solve_ivp

class Solver:
    def solve(self, problem, **kw):
        p = problem["params"]
        a, b, dl, g = p["alpha"], p["beta"], p["delta"], p["gamma"]
        def f(t, y):
            return [a * y[0] - b * y[0] * y[1], dl * y[0] * y[1] - g * y[1]]
        sol = solve_ivp(f, (problem["t0"], problem["t1"]), problem["y0"], method="DOP853",
                        rtol=1e-10, atol=1e-10, t_eval=[problem["t1"]])
        return sol.y[:, -1].tolist()

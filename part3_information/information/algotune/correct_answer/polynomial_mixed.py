import numpy as np


class Solver:
    def solve(self, problem, **kwargs):
        roots = np.roots(np.asarray(problem, dtype=float))
        roots = roots[np.lexsort((roots.imag, roots.real))][::-1]
        return roots.tolist()

import numpy as np

class Solver:
    def solve(self, problem, **kw):
        w, v = np.linalg.eigh(np.asarray(problem, float))
        return (w[::-1].tolist(), v[:, ::-1].T.tolist())

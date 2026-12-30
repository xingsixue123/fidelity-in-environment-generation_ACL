import numpy as np


class Solver:
    def solve(self, problem, **kwargs):
        A = np.asarray(problem["A"], dtype=float)
        # Ensure symmetry for eigh (cheap and guarantees correctness)
        if not np.array_equal(A, A.T):
            A = 0.5 * (A + A.T)
        w, v = np.linalg.eigh(A)
        np.maximum(w, 0.0, out=w)
        X = (v * w) @ v.T
        # Enforce symmetry of the output (removes numerical asymmetry)
        X = 0.5 * (X + X.T)
        return {"X": X}

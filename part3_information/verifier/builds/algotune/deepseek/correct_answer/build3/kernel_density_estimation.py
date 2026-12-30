import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        X = np.asarray(problem['data_points'], dtype=float)
        Xq = np.asarray(problem['query_points'], dtype=float)
        kernel = problem['kernel']
        bandwidth = float(problem['bandwidth'])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1]:
            return False
        if X.shape[0] == 0 or not bandwidth > 0.0:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Xq))):
            return False
        ref = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(X).score_samples(Xq)
        got_raw = solution['log_density']
        got = np.asarray(got_raw, dtype=float)
        if got.ndim != 1 or got.shape != ref.shape:
            return False
        for a, b in zip(got, ref):
            if np.isneginf(b):
                if not np.isneginf(a):
                    return False
            elif np.isposinf(b):
                if not np.isposinf(a):
                    return False
            else:
                if not np.isfinite(a):
                    return False
                if abs(float(a) - float(b)) > 1e-6 * (1.0 + abs(float(b))) + 1e-8:
                    return False
        return True
    except Exception:
        return False

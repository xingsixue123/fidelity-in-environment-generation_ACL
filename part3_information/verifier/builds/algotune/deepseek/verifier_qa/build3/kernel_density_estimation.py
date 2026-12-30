import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['data_points'], dtype=float)
        Xq = np.asarray(problem['query_points'], dtype=float)
        kernel = problem['kernel']
        bandwidth = float(problem['bandwidth'])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[0] == 0:
            return False
        if X.shape[1] != Xq.shape[1] or bandwidth <= 0:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Xq))):
            return False

        try:
            kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
            kde.fit(X)
            ref = np.asarray(kde.score_samples(Xq), dtype=float)
        except Exception:
            return False

        if not isinstance(solution, dict) or 'log_density' not in solution:
            return False
        values = solution['log_density']
        if not isinstance(values, (list, tuple, np.ndarray)) or len(values) != Xq.shape[0]:
            return False
        try:
            answer = np.asarray(values, dtype=float)
        except Exception:
            return False
        if answer.shape != ref.shape:
            return False

        ref_finite = np.isfinite(ref)
        ans_finite = np.isfinite(answer)
        if np.any(ans_finite != ref_finite):
            return False
        finite = ref_finite
        if np.any(np.abs(answer[finite] - ref[finite]) > 1e-6 + 1e-4 * np.abs(ref[finite])):
            return False
        return True
    except Exception:
        return False

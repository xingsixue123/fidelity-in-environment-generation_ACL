import os
import numpy as np
from threadpoolctl import threadpool_limits


def is_solution(problem, solution):
    try:
        if not isinstance(solution, (list, tuple)) or len(solution) != len(problem) - 1:
            return False
        if any(isinstance(value, complex) and not np.isfinite(value) for value in solution):
            return False
        values = []
        for value in solution:
            complex_value = complex(value)
            if not np.isfinite(complex_value):
                return False
            values.append(complex_value)
        old = os.environ.get("OPENBLAS_NUM_THREADS")
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        with threadpool_limits(limits=1):
            reference = np.roots(problem)
        if old is None:
            os.environ.pop("OPENBLAS_NUM_THREADS", None)
        else:
            os.environ["OPENBLAS_NUM_THREADS"] = old
        reference = sorted(reference, key=lambda z: (z.real, z.imag), reverse=True)
        answer = np.asarray(values)
        error = np.linalg.norm(answer - reference)
        scale = np.linalg.norm(reference) + 1e-12
        return bool(error / scale <= 1e-6)
    except Exception:
        return False

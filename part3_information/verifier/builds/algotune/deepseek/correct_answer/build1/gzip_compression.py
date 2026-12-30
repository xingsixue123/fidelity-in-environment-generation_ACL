import gzip
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        plain = problem["plaintext"]
        if not isinstance(plain, (bytes, bytearray, memoryview)):
            return False
        plain = bytes(plain)
        if not isinstance(solution, dict):
            return False
        data = solution["compressed_data"]
        if isinstance(data, np.ndarray) and data.dtype == np.uint8 and data.ndim == 1:
            data = data.tobytes()
        if not isinstance(data, (bytes, bytearray, memoryview)):
            return False
        data = bytes(data)
        if gzip.decompress(data) != plain:
            return False
        reference_size = len(gzip.compress(plain, compresslevel=9, mtime=0))
        return len(data) <= reference_size
    except Exception:
        return False

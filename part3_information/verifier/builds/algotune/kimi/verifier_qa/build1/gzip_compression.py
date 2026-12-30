import gzip
import math


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "compressed_data" not in solution:
            return False
        compressed = solution["compressed_data"]
        if not isinstance(compressed, bytes):
            return False
        compressed = bytes(compressed)
        plaintext = problem["plaintext"]
        if gzip.decompress(compressed) != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return bool(len(compressed) <= math.ceil(1.001 * len(reference)))
    except Exception:
        return False

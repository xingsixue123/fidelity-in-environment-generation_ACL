import gzip
import math


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        compressed = solution["compressed_data"]
        if type(compressed).__name__ != "bytes":
            return False
        compressed = bytes(compressed)
        plaintext = problem["plaintext"]
        if gzip.decompress(compressed) != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(compressed) <= math.ceil(1.001 * len(reference))
    except Exception:
        return False

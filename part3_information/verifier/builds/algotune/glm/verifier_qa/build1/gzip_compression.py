import gzip
import math


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        plaintext = problem.get("plaintext")
        if not isinstance(plaintext, bytes):
            return False
        data = solution.get("compressed_data")
        if not isinstance(data, bytes):
            return False
        if isinstance(data, (bytearray, memoryview)):
            return False
        if gzip.decompress(data) != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(data) <= math.ceil(1.001 * len(reference))
    except Exception:
        return False

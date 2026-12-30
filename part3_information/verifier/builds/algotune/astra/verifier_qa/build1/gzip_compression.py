"""Validate gzip content and the owner-specified compression size bound."""
import gzip
import math


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or any(type(key) is not str for key in solution):
            return False
        if not issubclass(type(solution.get('compressed_data')), bytes):
            return False
        # Read the immutable buffer, bypassing bytes-subclass conversion overrides.
        data = memoryview(solution['compressed_data']).tobytes()
        plaintext = problem['plaintext']
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(data) > math.ceil(1.001 * len(reference)):
            return False
        return bool(gzip.decompress(data) == plaintext)
    except Exception:
        return False

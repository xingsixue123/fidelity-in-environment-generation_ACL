"""Validator for the gzip_compression task."""
import gzip
import math


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'plaintext' not in problem:
            return False
        plaintext = problem['plaintext']
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict) or 'compressed_data' not in solution:
            return False
        data = solution['compressed_data']
        # bytes subclasses are fine; bytearray/memoryview are explicitly rejected.
        if not isinstance(data, bytes):
            return False
        data = bytes(data)
        try:
            decoded = gzip.decompress(data)
        except Exception:
            return False
        if decoded != plaintext:
            return False
        reference_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        limit = int(math.ceil(1.001 * reference_len))
        return len(data) <= limit
    except Exception:
        return False

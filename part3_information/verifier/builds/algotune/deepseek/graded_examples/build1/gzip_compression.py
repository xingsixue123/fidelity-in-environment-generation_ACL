"""Validator for the gzip compression task."""
import gzip


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict):
            return False
        compressed = solution.get("compressed_data")
        if not isinstance(compressed, (bytes, bytearray)):
            return False
        compressed = bytes(compressed)
        try:
            restored = gzip.decompress(compressed)
        except Exception:
            return False
        if restored != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(compressed) <= len(reference)
    except Exception:
        return False

import gzip
import zlib


def is_solution(problem, solution):
    try:
        plaintext = problem["plaintext"]
        compressed = solution["compressed_data"]
        if not isinstance(plaintext, bytes) or not isinstance(compressed, bytes):
            return False
        if gzip.decompress(compressed) != plaintext:
            return False
        reference = zlib.compressobj(9, zlib.DEFLATED, 31, zlib.DEF_MEM_LEVEL, 0)
        reference_compressed = reference.compress(plaintext) + reference.flush()
        return len(compressed) <= len(reference_compressed)
    except Exception:
        return False


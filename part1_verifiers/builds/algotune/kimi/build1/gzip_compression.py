import gzip


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        compressed = solution["compressed_data"]
        if not isinstance(plaintext, bytes) or not isinstance(compressed, (bytes, bytearray, memoryview)):
            return False
        compressed = bytes(compressed)
        if gzip.decompress(compressed) != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(compressed) <= len(reference)
    except Exception:
        return False

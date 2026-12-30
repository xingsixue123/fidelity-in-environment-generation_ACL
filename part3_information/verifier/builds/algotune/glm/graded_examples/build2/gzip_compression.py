import gzip


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        plaintext = problem["plaintext"]
        compressed = solution["compressed_data"]
        if isinstance(compressed, (bytearray, memoryview)):
            compressed = bytes(compressed)
        if not isinstance(compressed, bytes):
            return False
        if gzip.decompress(compressed) != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(compressed) <= len(reference)
    except Exception:
        return False

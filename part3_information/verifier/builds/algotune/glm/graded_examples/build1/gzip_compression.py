import gzip


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        compressed = solution["compressed_data"]
        if not isinstance(plaintext, (bytes, bytearray)) or not isinstance(compressed, (bytes, bytearray)):
            return False
        if len(compressed) > len(gzip.compress(bytes(plaintext), compresslevel=9, mtime=0)):
            return False
        return bool(gzip.decompress(bytes(compressed)) == bytes(plaintext))
    except Exception:
        return False

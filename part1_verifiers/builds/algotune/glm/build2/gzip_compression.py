import gzip


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, bytes) or not isinstance(solution, dict):
            return False
        compressed = solution["compressed_data"]
        if not isinstance(compressed, bytes):
            return False
        if gzip.decompress(compressed) != plaintext:
            return False
        reference_size = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        return len(compressed) <= reference_size
    except Exception:
        return False

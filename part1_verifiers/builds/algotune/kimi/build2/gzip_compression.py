import gzip


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, bytes) or not isinstance(solution, dict):
            return False
        compressed = solution["compressed_data"]
        if not isinstance(compressed, bytes):
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(compressed) > len(reference):
            return False
        return gzip.decompress(compressed) == plaintext
    except BaseException:
        return False

import gzip


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem['plaintext']
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict) or 'compressed_data' not in solution:
            return False
        data = solution['compressed_data']
        if not isinstance(data, (bytes, bytearray, memoryview)):
            return False
        data = bytes(data)
        if not data.startswith(b'\x1f\x8b'):
            return False
        try:
            restored = gzip.decompress(data)
        except Exception:
            return False
        if restored != plaintext:
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(data) <= len(reference)
    except Exception:
        return False

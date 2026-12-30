import gzip


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        plain = problem['plaintext']
        comp = solution['compressed_data']
        if not isinstance(plain, (bytes, bytearray)) or not isinstance(comp, (bytes, bytearray)):
            return False
        try:
            got = gzip.decompress(bytes(comp))
        except Exception:
            return False
        if got != bytes(plain):
            return False
        reference_size = len(gzip.compress(bytes(plain), compresslevel=9, mtime=0))
        return len(comp) <= reference_size
    except Exception:
        return False

import gzip
import math


def is_solution(problem, solution) -> bool:
    try:
        data = solution['compressed_data']
        if not isinstance(data, bytes):
            return False
        data = bytes(data)
        limit = math.ceil(1.001 * len(gzip.compress(problem['plaintext'], compresslevel=9, mtime=0)))
        return len(data) <= limit and gzip.decompress(data) == problem['plaintext']
    except Exception:
        return False

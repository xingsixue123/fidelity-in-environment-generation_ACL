import gzip
import math


def _check(problem, solution):
    if not isinstance(solution, dict) or 'compressed_data' not in solution:
        return False
    value = solution['compressed_data']
    if not isinstance(value, bytes):
        return False
    compressed = bytes(value)
    plaintext = problem['plaintext']
    if not isinstance(plaintext, bytes):
        return False
    reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
    if len(compressed) > math.ceil(1.001 * len(reference)):
        return False
    return gzip.decompress(compressed) == plaintext


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False

import gzip
import functools

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

@safe
def is_solution(problem, solution):
    data = solution['compressed_data']
    return (type(data) is bytes and data[:2] == b'\x1f\x8b'
            and len(data) <= len(gzip.compress(problem['plaintext'], compresslevel=9, mtime=0))
            and gzip.decompress(data) == problem['plaintext'])

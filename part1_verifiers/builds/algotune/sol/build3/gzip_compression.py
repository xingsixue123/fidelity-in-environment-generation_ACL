import gzip
import zlib


def is_solution(problem, solution) -> bool:
    try:
        plain = problem['plaintext']
        data = solution['compressed_data']
        if not isinstance(plain, bytes) or not isinstance(data, bytes):
            return False
        if len(data) > len(gzip.compress(plain, compresslevel=9, mtime=0)) or data[:2] != b'\x1f\x8b':
            return False
        obj = zlib.decompressobj(wbits=31)
        restored = obj.decompress(data, len(plain) + 1)
        return restored == plain and obj.eof and not obj.unused_data and not obj.unconsumed_tail
    except Exception:
        return False

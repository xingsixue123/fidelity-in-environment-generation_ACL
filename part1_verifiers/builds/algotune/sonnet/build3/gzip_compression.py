"""Validator for gzip_compression.

Accepts {'compressed_data': <bytes-like>} iff
  * it is a valid gzip stream (one or more concatenated members, CRC32 / length trailers verified by zlib, no
    trailing bytes) that decompresses to exactly problem['plaintext'];
  * len(compressed_data) <= len(gzip.compress(plaintext, compresslevel=9, mtime=0))  (the reference size).
"""
import gzip
import zlib


def is_solution(problem, solution):
    try:
        plain = problem["plaintext"]
        if isinstance(plain, (bytearray, memoryview)):
            plain = bytes(plain)
        if not isinstance(plain, bytes):
            return False
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        cd = solution["compressed_data"]
        if not isinstance(cd, (bytes, bytearray, memoryview)):
            return False
        data = bytes(cd)
        ref_size = len(gzip.compress(plain, compresslevel=9, mtime=0))
        if len(data) > ref_size or len(data) < 18:
            return False
        limit = len(plain)
        out = []
        total = 0
        while data:
            d = zlib.decompressobj(wbits=zlib.MAX_WBITS | 16)
            chunk = d.decompress(data, limit - total + 1)
            total += len(chunk)
            if total > limit:
                return False
            if not d.eof:
                return False
            out.append(chunk)
            data = d.unused_data
        return b"".join(out) == plain
    except Exception:
        return False

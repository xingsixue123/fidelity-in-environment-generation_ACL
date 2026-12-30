"""Validator for gzip_compression: compressed_data must be a valid gzip stream (header, deflate data, CRC32 and ISIZE
verified; no trailing garbage) that decompresses to exactly the plaintext, and must be no longer than the reference
output gzip.compress(plaintext, compresslevel=9, mtime=0)."""
import gzip
import struct
import zlib


def _decompress_checked(data: bytes, limit: int):
    """Decompress one or more concatenated gzip members; None if malformed, empty output limited to `limit` bytes."""
    out = []
    total = 0
    pos = 0
    n = len(data)
    if n == 0:
        return None
    while pos < n:
        d = zlib.decompressobj(wbits=31)           # gzip container: verifies header, CRC32 and length
        chunk = data[pos:]
        res = d.decompress(chunk, limit + 1 - total)
        if d.unconsumed_tail:                       # output exceeded the limit
            return None
        total += len(res)
        if total > limit or not d.eof:
            return None
        out.append(res)
        consumed = len(chunk) - len(d.unused_data)
        pos += consumed
    return b''.join(out)


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem['plaintext']
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict) or 'compressed_data' not in solution:
            return False
        comp = solution['compressed_data']
        if isinstance(comp, (bytearray, memoryview)):
            comp = bytes(comp)
        if not isinstance(comp, bytes):
            return False
        ref = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(comp) > len(ref):
            return False
        dec = _decompress_checked(comp, len(plaintext))
        if dec is None:
            return False
        return dec == plaintext
    except Exception:
        return False

"""Validator for the gzip_compression task.

`compressed_data` must be bytes (bytearray / memoryview accepted) forming a valid gzip stream (one or more complete
members, CRC32 and ISIZE checked, no trailing garbage) that decompresses exactly to the plaintext, and its length must
not exceed that of gzip.compress(plaintext, compresslevel=9, mtime=0) (the reference).
"""
import gzip
import zlib


def _gunzip_exact(data: bytes, expected: bytes) -> bool:
    """Decompress a (multi-member) gzip stream with bounded output; True iff it equals `expected` exactly."""
    limit = len(expected)
    out = bytearray()
    pos = 0
    n = len(data)
    if n == 0:
        return False
    while pos < n:
        d = zlib.decompressobj(wbits=31)  # gzip wrapper only; verifies header, CRC32 and ISIZE
        chunk = d.decompress(data[pos:], limit - len(out) + 1)
        out += chunk
        if len(out) > limit:
            return False
        # drain anything still pending (bounded)
        while d.unconsumed_tail and not d.eof:
            chunk = d.decompress(d.unconsumed_tail, limit - len(out) + 1)
            if not chunk:
                break
            out += chunk
            if len(out) > limit:
                return False
        if not d.eof:
            return False  # truncated / incomplete member
        consumed = (n - pos) - len(d.unused_data)
        if consumed <= 0:
            return False
        pos += consumed
    return bytes(out) == expected


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if isinstance(plaintext, (bytearray, memoryview)):
            plaintext = bytes(plaintext)
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        data = solution["compressed_data"]
        if isinstance(data, (bytearray, memoryview)):
            data = bytes(data)
        if not isinstance(data, bytes):
            return False
        ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        if len(data) > ref_len:
            return False
        return _gunzip_exact(data, plaintext)
    except Exception:
        return False

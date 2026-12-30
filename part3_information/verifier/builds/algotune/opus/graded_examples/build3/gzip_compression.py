"""Validator for gzip_compression.

Accepted iff compressed_data is a bytes-like gzip stream (one or more complete gzip members, CRC32/ISIZE checked,
no trailing bytes) that decompresses exactly to the plaintext, and its length is <= the length of
gzip.compress(plaintext, compresslevel=9, mtime=0) (the reference).
"""
import gzip
import zlib


def _gunzip_exact(data, expected):
    """Decompress a (multi-member) gzip stream with a size cap. Returns bytes or None."""
    limit = len(expected) + 1
    out = []
    total = 0
    pos = 0
    first = True
    while first or pos < len(data):
        first = False
        if len(data) - pos < 18 or data[pos] != 0x1F or data[pos + 1] != 0x8B or data[pos + 2] != 8:
            return None
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        chunk = d.decompress(data[pos:], max(1, limit - total))
        total += len(chunk)
        out.append(chunk)
        if total > len(expected):
            return None
        if d.unconsumed_tail:
            return None
        if not d.eof:
            return None
        consumed = len(data) - pos - len(d.unused_data)
        if consumed <= 0:
            return None
        pos += consumed
    return b"".join(out)


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if not isinstance(plaintext, (bytes, bytearray)):
        return False
    plaintext = bytes(plaintext)
    if not isinstance(solution, dict) or "compressed_data" not in solution:
        return False
    data = solution["compressed_data"]
    if isinstance(data, memoryview):
        data = data.tobytes()
    if not isinstance(data, (bytes, bytearray)):
        return False
    data = bytes(data)

    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(data) > ref_len:
        return False
    dec = _gunzip_exact(data, plaintext)
    if dec is None or dec != plaintext:
        return False
    # cross-check with the standard library decoder
    try:
        if gzip.decompress(data) != plaintext:
            return False
    except Exception:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

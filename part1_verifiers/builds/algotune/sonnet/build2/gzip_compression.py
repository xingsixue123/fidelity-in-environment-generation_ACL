"""Validator for gzip_compression.

compressed_data must be a valid gzip stream (header, CRC32 and length trailer verified by zlib) that decompresses
exactly to the plaintext, and must not be longer than the reference gzip.compress(plaintext, 9, mtime=0).
"""
import gzip
import zlib


def _decompress_bounded(data, limit):
    """Decompress one or more concatenated gzip members; fail if output exceeds `limit` bytes."""
    out = []
    total = 0
    rest = bytes(data)
    members = 0
    while rest:
        if members > 0 and not rest.strip(b"\x00"):
            break  # trailing zero padding after a complete member is tolerated by gzip
        d = zlib.decompressobj(wbits=16 + zlib.MAX_WBITS)  # gzip container only; verifies CRC32 and ISIZE
        chunk = d.decompress(rest, limit - total + 1)
        total += len(chunk)
        if total > limit:
            raise ValueError("too long")
        # drain remaining output of this member (bounded)
        while d.unconsumed_tail:
            chunk2 = d.decompress(d.unconsumed_tail, limit - total + 1)
            chunk += chunk2
            total += len(chunk2)
            if total > limit:
                raise ValueError("too long")
        if not d.eof:
            raise ValueError("truncated")
        out.append(chunk)
        members += 1
        rest = d.unused_data
    if members == 0:
        raise ValueError("empty")
    return b"".join(out)


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if not isinstance(plaintext, (bytes, bytearray)):
        return False
    plaintext = bytes(plaintext)
    if not isinstance(solution, dict) or "compressed_data" not in solution:
        return False
    cd = solution["compressed_data"]
    if not isinstance(cd, (bytes, bytearray, memoryview)):
        return False
    cd = bytes(cd)
    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(cd) > ref_len:
        return False
    if len(cd) < 18 or cd[:2] != b"\x1f\x8b":
        return False
    out = _decompress_bounded(cd, len(plaintext))
    return out == plaintext


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

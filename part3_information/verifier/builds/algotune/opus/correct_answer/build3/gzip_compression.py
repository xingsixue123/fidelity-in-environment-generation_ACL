"""Validator for the gzip_compression task.

The output must be a valid gzip stream (RFC 1952: one or more members, CRC32 and ISIZE
verified) that decompresses exactly to the plaintext, and it must be no longer than the
reference output gzip.compress(plaintext, compresslevel=9, mtime=0).
Decompression output is bounded so that decompression bombs cannot blow up memory/time.
"""
import gzip
import zlib


def _gunzip_bounded(data, limit):
    """Decompress a (possibly multi-member) gzip stream; None if invalid or > limit bytes."""
    out = []
    total = 0
    pos = 0
    n = len(data)
    members = 0
    while pos < n:
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)  # gzip wrapper only
        chunk = d.decompress(data[pos:], limit - total + 1)
        total += len(chunk)
        if total > limit:
            return None
        out.append(chunk)
        while d.unconsumed_tail and not d.eof:
            chunk = d.decompress(d.unconsumed_tail, limit - total + 1)
            if not chunk and d.unconsumed_tail and not d.eof:
                # no progress possible
                return None
            total += len(chunk)
            if total > limit:
                return None
            out.append(chunk)
        if not d.eof:
            return None  # truncated stream
        members += 1
        consumed = (n - pos) - len(d.unused_data)
        if consumed <= 0:
            return None
        pos += consumed
    if members == 0:
        return None
    return b"".join(out)


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if isinstance(plaintext, (bytearray, memoryview)):
        plaintext = bytes(plaintext)
    if not isinstance(plaintext, bytes):
        return False
    if not isinstance(solution, dict) or "compressed_data" not in solution:
        return False
    comp = solution["compressed_data"]
    if isinstance(comp, bytearray):
        comp = bytes(comp)
    if not isinstance(comp, bytes):
        return False
    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(comp) > ref_len:
        return False
    if len(comp) < 18 or comp[:2] != b"\x1f\x8b":
        return False
    out = _gunzip_bounded(comp, len(plaintext))
    if out is None:
        return False
    return out == plaintext


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

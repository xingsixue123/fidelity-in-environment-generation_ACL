"""Validator for gzip_compression.

Accept iff solution["compressed_data"] is a bytes-like object (bytes / bytearray) that is a valid
gzip stream (one or more members, nothing else) which decompresses exactly to the plaintext, and its
length is <= len(gzip.compress(plaintext, compresslevel=9, mtime=0)).
Decompression is bounded (never produces more than len(plaintext)+1 bytes).
"""
import gzip
import zlib


def _gunzip_bounded(data, limit):
    """Decompress a (possibly multi-member) gzip stream; return bytes or None if invalid/too long."""
    out = bytearray()
    pos = 0
    n = len(data)
    if n == 0:
        return None
    while pos < n:
        d = zlib.decompressobj(wbits=31)
        chunk = d.decompress(data[pos:], max(1, limit + 1 - len(out)))
        out += chunk
        if len(out) > limit:
            return None
        while not d.eof:
            if d.unconsumed_tail:
                more = d.decompress(d.unconsumed_tail, max(1, limit + 1 - len(out)))
                out += more
                if len(out) > limit:
                    return None
                if not more and not d.eof and not d.unconsumed_tail:
                    return None
            else:
                return None  # truncated stream
        consumed = (n - pos) - len(d.unused_data)
        if consumed <= 0:
            return None
        pos += consumed
    return bytes(out)


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        comp = solution["compressed_data"]
        if not isinstance(comp, (bytes, bytearray)):
            return False
        comp = bytes(comp)
        ref = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(comp) > len(ref):
            return False
        try:
            dec = _gunzip_bounded(comp, len(plaintext))
        except Exception:
            return False
        if dec is None:
            return False
        return dec == bytes(plaintext)
    except Exception:
        return False

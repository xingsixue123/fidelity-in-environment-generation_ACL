"""Validator for the gzip_compression task.

The output must be a gzip stream (RFC 1952; several concatenated members are allowed) that decompresses,
with valid CRC32/ISIZE trailers, to exactly the plaintext, and whose length must not exceed the length
of the reference output gzip.compress(plaintext, compresslevel=9, mtime=0).
"""
import gzip
import zlib


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _gunzip_exact(data, expected):
    """True iff `data` is a complete gzip stream (one or more members) decompressing exactly to `expected`.
    Decompression output is bounded, so decompression bombs cannot blow up memory."""
    limit = len(expected)
    out = bytearray()
    rest = data
    members = 0
    while True:
        if len(rest) < 18 or rest[:2] != b"\x1f\x8b":
            return False
        d = zlib.decompressobj(wbits=31)          # gzip wrapper: header parsed, CRC32 and ISIZE verified
        chunk = d.decompress(rest, limit - len(out) + 1)
        out += chunk
        if len(out) > limit:
            return False
        if not d.eof:
            # either more output is pending (=> too long) or the stream is truncated
            if d.unconsumed_tail:
                more = d.decompress(d.unconsumed_tail, 1)
                if more or not d.eof:
                    return False
            else:
                return False
        members += 1
        rest = d.unused_data
        if not rest or not rest.strip(b"\x00"):     # trailing NUL padding is tolerated, as in Python's gzip
            break
        if members > 100000:
            return False
    return bytes(out) == expected


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if not isinstance(plaintext, (bytes, bytearray)):
        return False
    plaintext = bytes(plaintext)
    if not isinstance(solution, dict) or "compressed_data" not in solution:
        return False
    data = solution["compressed_data"]
    if not isinstance(data, (bytes, bytearray)):
        return False
    data = bytes(data)

    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(data) > ref_len:
        return False
    return _gunzip_exact(data, plaintext)

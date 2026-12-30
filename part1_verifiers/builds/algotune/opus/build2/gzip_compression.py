"""Validator for the gzip_compression task.

Solution: {"compressed_data": bytes}.  Accepted iff the data is a well-formed gzip stream (one or more
members, CRC32 and ISIZE trailers verified, optional trailing zero padding as tolerated by
gzip.decompress) that decompresses to exactly the plaintext, and its length is <= the length of the
reference output gzip.compress(plaintext, compresslevel=9, mtime=0).  Decompression output is bounded to
len(plaintext)+1 bytes so a decompression bomb cannot exhaust memory.
"""
import gzip
import zlib

_GZIP_MAGIC = b"\x1f\x8b"


def _bounded_gunzip_equals(data, expected):
    """Return True iff `data` is a valid gzip stream whose decompressed content equals `expected`."""
    limit = len(expected)
    out = bytearray()
    rest = bytes(data)
    members = 0
    while True:
        if members > 0:
            rest = rest.lstrip(b"\x00")      # gzip.decompress tolerates trailing zero padding
            if not rest:
                break
        if len(rest) < 18 or rest[:2] != _GZIP_MAGIC:
            return False
        d = zlib.decompressobj(wbits=31)    # gzip wrapper: header, CRC32 and ISIZE are verified by zlib
        chunk = d.decompress(rest, limit - len(out) + 1)
        out += chunk
        if len(out) > limit:
            return False
        if d.unconsumed_tail:
            # output limit hit before input exhausted -> content longer than expected (or bomb)
            return False
        if not d.eof:
            return False                     # truncated stream
        members += 1
        rest = d.unused_data
        if out != expected[: len(out)]:
            return False
    return bytes(out) == expected


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if isinstance(plaintext, (bytearray, memoryview)):
        plaintext = bytes(plaintext)
    if not isinstance(plaintext, bytes):
        return False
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
    return _bounded_gunzip_equals(data, plaintext)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

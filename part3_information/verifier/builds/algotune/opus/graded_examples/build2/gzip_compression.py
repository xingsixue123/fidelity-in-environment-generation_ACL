"""Validator for gzip_compression.

Solution must be {"compressed_data": bytes}. Checks: its length is <= the length of the reference
gzip.compress(plaintext, compresslevel=9, mtime=0); it is a valid gzip stream (one or more members, CRC/ISIZE
verified, only zero padding allowed between/after members, same acceptance as gzip.decompress); decompressing it
gives exactly the plaintext (decompression is output-limited so a bomb cannot exhaust memory).
"""
import gzip
import zlib


def _gunzip_limited(data, limit):
    out = []
    total = 0
    first = True
    while True:
        if not first:
            data = data.lstrip(b"\x00")
            if not data:
                break
        if len(data) < 18 or data[:2] != b"\x1f\x8b":
            return None
        first = False
        d = zlib.decompressobj(31)
        chunk = d.decompress(data, limit - total + 1)
        total += len(chunk)
        out.append(chunk)
        if total > limit:
            return None
        if not d.eof:
            return None
        data = d.unused_data
    return b"".join(out)


def _check(problem, solution):
    if not isinstance(solution, dict) or "compressed_data" not in solution:
        return False
    comp = solution["compressed_data"]
    if isinstance(comp, bytearray):
        comp = bytes(comp)
    if not isinstance(comp, bytes):
        return False
    plaintext = problem["plaintext"]
    if isinstance(plaintext, (bytearray, memoryview)):
        plaintext = bytes(plaintext)
    ref = gzip.compress(plaintext, compresslevel=9, mtime=0)
    if len(comp) > len(ref):
        return False
    dec = _gunzip_limited(comp, len(plaintext))
    if dec is None:
        return False
    return dec == plaintext


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

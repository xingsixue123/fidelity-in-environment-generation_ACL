"""Validator for the gzip_compression task.

Accepted: {"compressed_data": data} where data is a bytes-like object that
  * is a well-formed gzip stream (one or more gzip members, CRC32 and ISIZE trailers verified by zlib, no
    trailing garbage),
  * decompresses exactly to problem["plaintext"] (decompression is capped so gzip bombs cannot blow up),
  * is no longer than gzip.compress(plaintext, compresslevel=9, mtime=0) (the reference).
"""
import gzip
import zlib


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _gunzip_bounded(data, limit):
    """Decompress a (multi-member) gzip stream; return None if malformed or longer than limit."""
    out = []
    total = 0
    rest = data
    members = 0
    while True:
        if members > 0 and len(rest) == 0:
            break
        d = zlib.decompressobj(wbits=31)  # gzip wrapper only; verifies CRC32 and ISIZE
        chunk = d.decompress(rest, limit + 1 - total)
        total += len(chunk)
        if total > limit:
            return None
        out.append(chunk)
        if d.unconsumed_tail:
            # output limit reached but input not consumed -> longer than allowed
            more = d.decompress(d.unconsumed_tail, 1)
            if more:
                return None
            if d.unconsumed_tail:
                return None
        if not d.eof:
            return None  # truncated stream
        rest = d.unused_data
        members += 1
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
    if len(data) > ref_len or len(data) == 0:
        return False
    out = _gunzip_bounded(data, len(plaintext))
    if out is None:
        return False
    return out == plaintext

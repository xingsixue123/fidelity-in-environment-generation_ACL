"""Validator for the gzip compression task."""
import gzip
import zlib


def _gunzip_bounded(data: bytes, limit: int):
    """Decompress a (possibly multi-member) gzip stream; return the bytes or None if
    the stream is invalid/truncated/has trailing garbage or expands beyond `limit` bytes."""
    out = []
    total = 0
    rest = data
    members = 0
    while rest:
        d = zlib.decompressobj(wbits=31)        # gzip container only, CRC32/ISIZE verified by zlib
        chunk = d.decompress(rest, limit + 1 - total)
        total += len(chunk)
        if total > limit:
            return None
        if not d.eof:
            return None                          # truncated or output limit hit
        out.append(chunk)
        rest = d.unused_data
        members += 1
        if members > 64:
            return None
    if members == 0:
        return None
    return b"".join(out)


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)

        if not hasattr(solution, "keys") or "compressed_data" not in solution:
            return False
        comp = solution["compressed_data"]
        if not isinstance(comp, (bytes, bytearray)):
            return False
        comp = bytes(comp)

        # reference size: gzip level 9, deterministic (mtime = 0)
        ref_size = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        if len(comp) > ref_size:
            return False

        # must be a valid gzip stream that decompresses exactly to the plaintext
        if comp[:2] != b"\x1f\x8b":
            return False
        dec = _gunzip_bounded(comp, len(plaintext))
        if dec is None:
            return False
        return dec == plaintext
    except Exception:
        return False

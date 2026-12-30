import gzip
import zlib


def _decompress_exact(data: bytes, limit: int):
    """Decompress a (possibly multi-member) gzip stream, never producing more than `limit` bytes.
    Returns the decompressed bytes or None when the stream is not a clean, complete gzip stream."""
    out = []
    total = 0
    rest = bytes(data)
    if not rest:
        return None
    while rest:
        d = zlib.decompressobj(wbits=31)  # gzip wrapper only (header, CRC32 and ISIZE verified)
        chunk = d.decompress(rest, limit + 1 - total)
        total += len(chunk)
        if total > limit:
            return None
        out.append(chunk)
        if not d.eof:
            # truncated stream, or the output cap was hit before the end was reached
            chunk2 = b""
            while d.unconsumed_tail:
                chunk2 = d.decompress(d.unconsumed_tail, limit + 1 - total)
                total += len(chunk2)
                if total > limit:
                    return None
                out.append(chunk2)
            if not d.eof:
                return None
        rest = d.unused_data
    return b"".join(out)


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        comp = solution["compressed_data"]
        if not isinstance(comp, (bytes, bytearray)):
            return False
        comp = bytes(comp)
        # must be a valid gzip stream that decompresses to exactly the plaintext
        got = _decompress_exact(comp, len(plaintext))
        if got is None or got != plaintext:
            return False
        # and must not be larger than the reference (gzip level 9, mtime 0)
        ref = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return len(comp) <= len(ref)
    except Exception:
        return False

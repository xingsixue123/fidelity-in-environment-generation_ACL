"""Validator for the gzip compression task."""
import gzip
import zlib


def _decompresses_to(data, plaintext):
    """Safely decompress gzip data, bounded to len(plaintext) output bytes."""
    if not data:
        return False
    limit = len(plaintext)
    out = bytearray()
    rest = data
    while rest:
        decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            chunk = decomp.decompress(rest, limit - len(out) + 1)
        except Exception:
            return False
        if len(out) + len(chunk) > limit:
            return False
        out.extend(chunk)
        if decomp.unconsumed_tail:
            return False
        try:
            tail = decomp.flush()
        except Exception:
            return False
        if len(out) + len(tail) > limit:
            return False
        out.extend(tail)
        if not decomp.eof:
            return False
        rest = decomp.unused_data
    return bytes(out) == plaintext


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)
        compressed = solution["compressed_data"]
        if not isinstance(compressed, (bytes, bytearray)):
            return False
        compressed = bytes(compressed)

        # Must be a valid gzip stream whose payload is exactly the plaintext.
        if not _decompresses_to(compressed, plaintext):
            return False

        reference_size = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        return len(compressed) <= reference_size
    except Exception:
        return False

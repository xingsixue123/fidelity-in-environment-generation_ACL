"""Validator for gzip_compression.

solution = {"compressed_data": bytes}.  Accepted iff the data is a valid gzip stream (RFC 1952; CRC32 and length
trailer are verified; concatenated members are allowed, trailing garbage is not) that decompresses to exactly
problem["plaintext"], and its length is <= the length of the benchmark's reference output, i.e.
gzip.compress(plaintext, compresslevel=9, mtime=0).
"""
import gzip
import zlib


def _gunzip_exact(data, expected):
    """Return True iff `data` is a well-formed gzip stream whose decompressed content is exactly `expected`."""
    out = bytearray()
    limit = len(expected)
    rest = bytes(data)
    n_members = 0
    while rest:
        d = zlib.decompressobj(wbits=31)                 # gzip wrapper: header, CRC32 and ISIZE are checked
        chunk = d.decompress(rest, limit - len(out) + 1)  # never inflate more than needed (zip-bomb guard)
        out += chunk
        if len(out) > limit or d.unconsumed_tail:
            return False
        if not d.eof:
            return False
        rest = d.unused_data
        n_members += 1
    if n_members == 0:
        return False
    return bytes(out) == expected


def _is_solution(problem, solution):
    try:
        plaintext = problem["plaintext"]
        if isinstance(plaintext, (bytearray, memoryview)):
            plaintext = bytes(plaintext)
        if not isinstance(plaintext, bytes):
            return False
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        data = solution["compressed_data"]
        if not isinstance(data, (bytes, bytearray, memoryview)):
            return False
        data = bytes(data)
        if len(data) < 18:
            return False
        ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        if len(data) > ref_len:
            return False
        return _gunzip_exact(data, plaintext)
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False

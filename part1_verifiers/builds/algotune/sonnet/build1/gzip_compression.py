"""Validator for gzip_compression: the compressed bytes must be a valid gzip stream that decompresses to exactly the
plaintext, and must not be larger than the reference (gzip level 9, mtime=0)."""
import gzip
import zlib


def _bytes_of(x):
    if isinstance(x, (bytes, bytearray)):
        return bytes(x)
    if isinstance(x, memoryview):
        return x.tobytes()
    raise ValueError('not bytes')


def is_solution(problem, solution):
    try:
        plaintext = _bytes_of(problem['plaintext'])
        if not isinstance(solution, dict) or 'compressed_data' not in solution:
            return False
        comp = _bytes_of(solution['compressed_data'])
        # must be a gzip container (magic bytes, deflate method)
        if len(comp) < 18 or comp[0] != 0x1f or comp[1] != 0x8b or comp[2] != 8:
            return False
        ref_size = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        if len(comp) > ref_size:
            return False
        # bounded decompression (protects against decompression bombs); gzip members are concatenable
        out = bytearray()
        data = comp
        limit = len(plaintext) + 1
        while data:
            d = zlib.decompressobj(wbits=31)
            chunk = d.decompress(data, limit - len(out))
            out += chunk
            if len(out) > len(plaintext):
                return False
            if not d.eof:
                return False  # truncated stream
            data = d.unused_data
            if data and (len(data) < 18 or data[0] != 0x1f or data[1] != 0x8b):
                return False  # trailing garbage
        return bytes(out) == plaintext
    except Exception:
        return False

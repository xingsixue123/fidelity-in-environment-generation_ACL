import gzip
import zlib


def _as_bytes(x):
    if isinstance(x, (bytes, bytearray)):
        return bytes(x)
    if isinstance(x, memoryview):
        return x.tobytes()
    return None


def is_solution(problem, solution) -> bool:
    try:
        plain = _as_bytes(problem["plaintext"])
        if plain is None:
            return False
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        comp = _as_bytes(solution["compressed_data"])
        if comp is None or len(comp) < 18:
            return False
        # size bound: no larger than the reference (gzip level 9, mtime 0)
        ref_size = len(gzip.compress(plain, compresslevel=9, mtime=0))
        if len(comp) > ref_size:
            return False
        # must be a well-formed gzip stream (header, deflate data, CRC32 and ISIZE verified by zlib)
        # that decompresses to exactly the plaintext; decompression is bounded to avoid bombs.
        limit = len(plain)
        out = bytearray()
        data = comp
        members = 0
        while data:
            d = zlib.decompressobj(wbits=31)
            chunk = d.decompress(data, limit - len(out) + 1)
            out += chunk
            if len(out) > limit:
                return False
            if not d.eof:
                return False
            members += 1
            data = d.unused_data
            if members > 1000:
                return False
        if members == 0:
            return False
        return bytes(out) == plain
    except Exception:
        return False

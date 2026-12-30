import gzip
import math
import zlib


def _decompress_limited(data, limit):
    out = bytearray()
    while data:
        dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
        while True:
            chunk = dec.decompress(data, limit + 1 - len(out))
            out.extend(chunk)
            if len(out) > limit:
                return None
            if dec.unconsumed_tail:
                data = dec.unconsumed_tail
                continue
            break
        if not dec.eof:
            return None
        data = dec.unused_data.lstrip(b"\x00")
    return bytes(out)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "plaintext" not in problem or "compressed_data" not in solution:
            return False
        plain = problem["plaintext"]
        if not isinstance(plain, bytes):
            return False
        plain = bytes(plain)
        compressed = solution["compressed_data"]
        if not isinstance(compressed, bytes):
            return False
        compressed = bytes(compressed)

        reference = gzip.compress(plain, compresslevel=9, mtime=0)
        max_len = math.ceil(1.001 * len(reference))
        if len(compressed) > max_len:
            return False
        if len(plain) == 0 and len(compressed) == 0:
            return True
        restored = _decompress_limited(compressed, len(plain))
        return restored is not None and restored == plain
    except Exception:
        return False

import gzip
import zlib


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        data = solution["compressed_data"]
        if not isinstance(plaintext, bytes) or not isinstance(data, (bytes, bytearray)):
            return False
        data = bytes(data)
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(data) > len(reference):
            return False
        decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
        decoded = decoder.decompress(data, len(plaintext) + 1)
        if len(decoded) > len(plaintext) or decoded != plaintext:
            return False
        if not decoder.eof or decoder.unused_data:
            return False
        return True
    except Exception:
        return False

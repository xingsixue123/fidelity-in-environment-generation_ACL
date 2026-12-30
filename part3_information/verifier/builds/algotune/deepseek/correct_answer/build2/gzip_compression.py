import gzip
import zlib


def _strict_decompress(data, limit):
    output = bytearray()
    remaining = data
    saw_member = False
    while remaining:
        decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            output.extend(decompressor.decompress(remaining, limit + 1 - len(output)))
            output.extend(decompressor.flush())
        except Exception:
            return None
        if len(output) > limit or decompressor.unconsumed_tail:
            return None
        if not decompressor.eof:
            return None
        saw_member = True
        remaining = decompressor.unused_data
    if not saw_member:
        return None
    return bytes(output)


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            return False
        plaintext = bytes(plaintext)

        compressed = solution["compressed_data"]
        if not isinstance(compressed, (bytes, bytearray, memoryview)):
            return False
        compressed = bytes(compressed)

        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(compressed) > len(reference):
            return False
        return _strict_decompress(compressed, len(plaintext)) == plaintext
    except Exception:
        return False

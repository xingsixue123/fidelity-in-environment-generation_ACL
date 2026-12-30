import zlib


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        compressed = solution["compressed_data"]
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            return False
        if not isinstance(compressed, (bytes, bytearray, memoryview)):
            return False
        plaintext = bytes(plaintext)
        compressed = bytes(compressed)
        compressor = zlib.compressobj(9, zlib.DEFLATED, 31, zlib.DEF_MEM_LEVEL, 0)
        reference = compressor.compress(plaintext) + compressor.flush()
        if len(compressed) > len(reference):
            return False
        return zlib.decompress(compressed, 31) == plaintext
    except Exception:
        return False

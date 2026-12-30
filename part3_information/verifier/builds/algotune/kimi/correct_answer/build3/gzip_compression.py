import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        compressed = solution["compressed_data"]
        if not isinstance(plaintext, bytes) or not isinstance(compressed, (bytes, bytearray, memoryview)):
            return False
        compressed = bytes(compressed)
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
            decompressed = stream.read(len(plaintext) + 1)
            if decompressed != plaintext or stream.read(1):
                return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        return bool(len(compressed) <= len(reference))
    except Exception:
        return False

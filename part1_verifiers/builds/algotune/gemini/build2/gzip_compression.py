import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "plaintext" not in problem or "compressed_data" not in solution:
            return False

        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext_bytes = bytes(plaintext)

        compressed_data = solution["compressed_data"]
        if not isinstance(compressed_data, (bytes, bytearray)):
            return False
        compressed_bytes = bytes(compressed_data)

        # Bounded decompression prevents gzip-bomb OOM while validating headers, CRC32, ISIZE, and trailing garbage
        with gzip.GzipFile(fileobj=io.BytesIO(compressed_bytes), mode="rb") as f:
            decompressed = f.read(len(plaintext_bytes) + 1)

        if decompressed != plaintext_bytes:
            return False

        ref_compressed = gzip.compress(plaintext_bytes, compresslevel=9, mtime=0)
        if len(compressed_bytes) > len(ref_compressed):
            return False

        return True
    except Exception:
        return False

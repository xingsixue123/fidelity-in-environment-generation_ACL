import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        plaintext = problem.get("plaintext")
        compressed = solution.get("compressed_data")
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            return False
        if not isinstance(compressed, (bytes, bytearray, memoryview)):
            return False
        plaintext = bytes(plaintext)
        compressed = bytes(compressed)
        reference_size = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        if len(compressed) > reference_size:
            return False

        with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
            decoded = stream.read(len(plaintext) + 1)
            if decoded != plaintext:
                return False
            if stream.read(1):
                return False
        return True
    except Exception:
        return False

import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(problem["plaintext"], bytes):
            return False
        compressed = solution["compressed_data"]
        plaintext = problem["plaintext"]
        if not isinstance(compressed, bytes):
            return False
        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(compressed) > len(reference):
            return False
        with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
            decompressed = stream.read(len(plaintext) + 1)
            if len(decompressed) <= len(plaintext) and stream.read(1):
                return False
        return decompressed == plaintext
    except Exception:
        return False

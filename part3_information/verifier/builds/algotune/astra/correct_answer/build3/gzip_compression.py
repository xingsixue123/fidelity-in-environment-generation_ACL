"""Validate gzip content and the specified level-9 reference size limit."""
import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        data = solution["compressed_data"]
        plaintext = problem["plaintext"]
        if not isinstance(data, bytes) or len(data) < 18 or data[:3] != b"\x1f\x8b\x08":
            return False
        if len(data) > len(gzip.compress(plaintext, compresslevel=9, mtime=0)):
            return False
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
            # Reading one extra byte detects excess output without expanding a bomb.
            decoded = stream.read(len(plaintext) + 1)
        return bool(decoded == plaintext)
    except Exception:
        return False

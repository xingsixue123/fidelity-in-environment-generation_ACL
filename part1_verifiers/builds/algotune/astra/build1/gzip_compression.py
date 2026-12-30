"""Validate the gzip stream, its complete payload, and the compression-size bound."""
import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        data = solution["compressed_data"]
        if not isinstance(data,(bytes,bytearray,memoryview)):
            return False
        data = bytes(data)
        plaintext = problem["plaintext"]
        if not data.startswith(b"\x1f\x8b\x08"):
            return False
        limit = len(gzip.compress(plaintext,compresslevel=9,mtime=0))
        if len(data) > limit:
            return False
        # Reading one extra byte also checks EOF/trailers; never expand a bomb.
        with gzip.GzipFile(fileobj=io.BytesIO(data),mode="rb") as stream:
            return bool(stream.read(len(plaintext)+1) == plaintext)
    except Exception:
        return False

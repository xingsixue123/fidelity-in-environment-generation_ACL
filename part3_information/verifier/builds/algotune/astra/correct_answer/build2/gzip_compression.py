"""Validate gzip content and the reference compressed-size bound."""
import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        data = solution['compressed_data']
        plaintext = problem['plaintext']
        if not isinstance(data, bytes) or len(data) < 18 or not data.startswith(b'\x1f\x8b\x08'):
            return False
        if len(data) > len(gzip.compress(plaintext, compresslevel=9, mtime=0)):
            return False
        # Bound decompression even for deliberately explosive streams.
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode='rb') as stream:
            decoded = stream.read(len(plaintext) + 1)
        return bool(decoded == plaintext)
    except Exception:
        return False

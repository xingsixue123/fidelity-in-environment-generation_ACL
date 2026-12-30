"""Standalone solution validator for gzip_compression."""

import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        data = solution["compressed_data"]
        if not isinstance(data, bytes) or len(data) < 18 or data[:2] != b'\x1f\x8b':
            return False
        plaintext = problem["plaintext"]
        if len(data) > len(gzip.compress(plaintext, compresslevel=9, mtime=0)):
            return False
        # Bound decompression even when a small submitted stream is a zip bomb.
        # Reading one extra byte also forces CRC/trailer validation at exact length.
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
            decoded = stream.read(len(plaintext) + 1)
        return decoded == plaintext
    except Exception:
        return False

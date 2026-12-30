"""Validate gzip contents and the reference compressed-size bound."""
import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        compressed = solution['compressed_data']
        if not isinstance(compressed, bytes) or len(compressed)<18 or compressed[:3] != b'\x1f\x8b\x08':
            return False
        plaintext = problem['plaintext']
        if len(compressed) > len(gzip.compress(plaintext, compresslevel=9, mtime=0)):
            return False
        # Bound decoded size, including concatenated members, before allocating it.
        with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode='rb') as stream:
            decoded = stream.read(len(plaintext) + 1)
            if decoded != plaintext or stream.read(1):
                return False
        return True
    except Exception:
        return False

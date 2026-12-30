import gzip
import io
import math


def _safe_decompress(data, size_limit):
    out = bytearray()
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as handle:
            while True:
                chunk = handle.read(65536)
                if not chunk:
                    break
                out.extend(chunk)
                if len(out) > size_limit:
                    return None
    except Exception:
        return None
    return bytes(out)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'compressed_data' not in solution:
            return False
        data = solution['compressed_data']
        # Only real bytes are accepted; bytes subclasses are normalised, but
        # bytearray / memoryview are rejected.
        if not isinstance(data, bytes):
            return False
        if type(data) is not bytes:
            data = bytes(data)

        plaintext = problem['plaintext']
        if not isinstance(plaintext, bytes):
            plaintext = bytes(plaintext)

        reference = gzip.compress(plaintext, compresslevel=9, mtime=0)
        limit = math.ceil(1.001 * len(reference))
        if len(data) > limit:
            return False

        decoded = _safe_decompress(data, len(plaintext))
        if decoded is None or decoded != plaintext:
            return False
        return True
    except Exception:
        return False

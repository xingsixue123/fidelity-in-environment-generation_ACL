"""Validate gzip contents and the owner's compressed-size allowance."""
import gzip
import io
import math


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict:
            return False
        if any(type(key) is not str for key in solution):
            return False
        data = solution['compressed_data']
        if not isinstance(data, bytes):
            return False
        # The buffer copy bypasses an overridden __bytes__ or __len__.
        data = memoryview(data).tobytes()
        plaintext = problem['plaintext']
        limit = math.ceil(1.001 * len(gzip.compress(plaintext, compresslevel=9, mtime=0)))
        if len(data) > limit:
            return False
        # Bound the output before the exact gzip.decompress compatibility check.
        # A small malicious stream must not allocate arbitrarily large plaintext.
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode='rb') as stream:
            if stream.read(len(plaintext)+1) != plaintext:
                return False
        return gzip.decompress(data) == plaintext
    except Exception:
        return False

"""Check bounded, complete gzip decoding and the exact reference size limit."""
import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem['plaintext']
        data = solution['compressed_data']
        if not isinstance(data, bytes):
            return False
        data = bytes(data)
        if len(data) < 20 or data[:3] != b'\x1f\x8b\x08':
            return False
        if len(data) > len(gzip.compress(plaintext, compresslevel=9, mtime=0)):
            return False
        # Reading one extra byte prevents a compressed bomb from allocating without bound.
        # GzipFile also checks member trailers, CRCs, and concatenated members.
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode='rb') as stream:
            decoded = stream.read(len(plaintext) + 1)
            return bool(decoded == plaintext and stream.read(1) == b'')
    except Exception:
        return False

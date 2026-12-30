import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        data = solution['compressed_data']
        if not isinstance(data, bytes) or len(data) > len(gzip.compress(problem['plaintext'], compresslevel=9, mtime=0)):
            return False
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            plaintext = problem['plaintext']
            return stream.read(len(plaintext) + 1) == plaintext and stream.read(1) == b''
    except Exception:
        return False

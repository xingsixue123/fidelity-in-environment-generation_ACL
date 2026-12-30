import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        payload = solution['compressed_data']
        if not isinstance(payload, bytes):
            return False
        plaintext = problem['plaintext']
        if len(payload) > len(gzip.compress(plaintext, compresslevel=9, mtime=0)):
            return False
        with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream:
            data = stream.read(len(plaintext) + 1)
            if len(data) != len(plaintext) or data != plaintext:
                return False
            return stream.read(1) == b''
    except BaseException:
        return False

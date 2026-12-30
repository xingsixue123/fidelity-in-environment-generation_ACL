import gzip
import io


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray, memoryview)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict):
            return False
        data = solution["compressed_data"]
        if not isinstance(data, (bytes, bytearray, memoryview)):
            return False
        data = bytes(data)
        if len(data) < 10 or data[0:2] != b"\x1f\x8b" or data[2] != 8:
            return False
        if int.from_bytes(data[4:8], "little") != 0:
            return False
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as f:
            out = f.read(len(plaintext) + 1)
            extra = f.read(1)
        return not extra and out == plaintext
    except Exception:
        return False

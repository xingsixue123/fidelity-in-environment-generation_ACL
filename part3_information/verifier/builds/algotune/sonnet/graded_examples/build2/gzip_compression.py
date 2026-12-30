import gzip
import io


def _to_bytes(x):
    if isinstance(x, bytes):
        return x
    if isinstance(x, (bytearray, memoryview)):
        return bytes(x)
    raise ValueError("bytes expected")


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        plaintext = _to_bytes(problem["plaintext"])
        comp = _to_bytes(solution["compressed_data"])
        if len(comp) < 18:  # smallest possible gzip member: 10 byte header + 8 byte trailer
            return False

        # 1. must be a valid gzip stream (header, deflate data, CRC32 and ISIZE are verified at EOF)
        #    that decompresses exactly to the plaintext.  Read at most len+1 bytes (decompression-bomb guard).
        with gzip.GzipFile(fileobj=io.BytesIO(comp), mode="rb") as f:
            out = f.read(len(plaintext) + 1)
        if out != plaintext:
            return False

        # 2. size must not exceed that of the reference (gzip level 9, mtime=0)
        ref = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(comp) > len(ref):
            return False
        return True
    except Exception:
        return False

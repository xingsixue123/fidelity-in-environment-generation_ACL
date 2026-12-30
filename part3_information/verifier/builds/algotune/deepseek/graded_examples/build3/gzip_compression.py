import gzip
import zlib


def is_solution(problem, solution) -> bool:
    try:
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)
        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        comp = solution["compressed_data"]
        if not isinstance(comp, (bytes, bytearray, memoryview)):
            return False
        comp = bytes(comp)

        # The reference uses deterministic gzip level 9.
        ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
        if len(comp) > ref_len:
            return False

        # Decompress with a bound so a malicious stream cannot blow up memory.
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out = d.decompress(comp, len(plaintext) + 1)
        if len(out) != len(plaintext):
            return False
        return out == plaintext
    except Exception:
        return False

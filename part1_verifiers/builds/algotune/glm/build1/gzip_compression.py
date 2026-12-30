import gzip

from _validator_utils import valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("compressed_data",)):
            return False
        plaintext = problem["plaintext"]
        compressed_data = solution["compressed_data"]
        if not isinstance(plaintext, (bytes, bytearray)) or not isinstance(compressed_data, (bytes, bytearray)):
            return False
        decompressed = gzip.decompress(bytes(compressed_data))
        if decompressed != bytes(plaintext):
            return False
        reference = gzip.compress(bytes(plaintext), compresslevel=9, mtime=0)
        return len(compressed_data) <= len(reference)
    except Exception:
        return False


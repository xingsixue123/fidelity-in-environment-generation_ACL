import gzip


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        plaintext = problem.get("plaintext")
        data = solution.get("compressed_data")
        if not isinstance(plaintext, bytes) or isinstance(plaintext, (bytearray, memoryview)) or not isinstance(data, bytes) or isinstance(data, (bytearray, memoryview)):
            return False
        plaintext, data = bytes(plaintext), bytes(data)
        if len(data) > len(plaintext) + (len(plaintext) + 999) // 1000:
            return False
        return gzip.decompress(data) == plaintext
    except Exception:
        return False

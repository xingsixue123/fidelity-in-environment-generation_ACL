import gzip
import io

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get('compressed_data'), bytes): return False
        data = solution['compressed_data']
        if len(data) > len(gzip.compress(problem['plaintext'], compresslevel=9, mtime=0)): return False
        if data[:2] != b'\x1f\x8b': return False
        with gzip.GzipFile(fileobj=io.BytesIO(data),mode='rb') as stream:
            return stream.read(len(problem['plaintext'])+1) == problem['plaintext'] and stream.read(1) == b''
    except Exception: return False

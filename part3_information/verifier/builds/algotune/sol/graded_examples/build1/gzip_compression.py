
import gzip
def _check(problem, solution):
    if not isinstance(solution,dict) or not isinstance(solution.get('compressed_data'),bytes): return False
    data=solution['compressed_data']
    return len(data)<=len(gzip.compress(problem['plaintext'],compresslevel=9,mtime=0)) and gzip.decompress(data)==problem['plaintext']

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

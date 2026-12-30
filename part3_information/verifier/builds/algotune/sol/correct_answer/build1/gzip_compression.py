import gzip

def is_solution(problem, solution) -> bool:
    try:
        compressed=solution['compressed_data']
        if not isinstance(compressed,bytes):
            return False
        plaintext=problem['plaintext']
        if len(compressed)>len(gzip.compress(plaintext,compresslevel=9,mtime=0)):
            return False
        return gzip.decompress(compressed)==plaintext
    except Exception:
        return False

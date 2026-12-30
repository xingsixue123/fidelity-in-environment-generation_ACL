import gzip,io

def is_solution(problem, solution) -> bool:
    try:
        raw=problem['plaintext'];data=solution['compressed_data']
        if not isinstance(data,bytes) or len(data)>len(gzip.compress(raw,compresslevel=9,mtime=0)):return False
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:
            unpacked=g.read(len(raw)+1)
            if unpacked!=raw or g.read(1):return False
        return True
    except BaseException:return False

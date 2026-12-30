import gzip
import zlib

def is_solution(problem, solution) -> bool:
    try:
        plain=problem['plaintext']
        packed=solution['compressed_data']
        if not isinstance(plain,bytes) or not isinstance(packed,bytes):
            return False
        if len(packed)>len(gzip.compress(plain,mtime=0)):
            return False
        dec=zlib.decompressobj(wbits=31)
        output=dec.decompress(packed,len(plain)+1)
        output+=dec.flush(len(plain)+1-len(output))
        return dec.eof and not dec.unused_data and output==plain
    except Exception:
        return False

"""Validator for the gzip_compression task (standard library only).

Accepted: a `bytes` value that gzip.decompress() turns back into exactly the plaintext (multi-member streams and any
optional header fields are fine; the header CRC is not verified, like Python's gzip) and that is no longer than
ceil(1.001 * len(gzip.compress(plaintext, 9, mtime=0))).  Decompression is bounded by the plaintext length so a
decompression bomb cannot stall the validator.
"""
import gzip
import math
import struct
import zlib


def _bounded_gunzip(data, limit):
    """Same acceptance rules as gzip.decompress(data) but never produces more than `limit` bytes.
    Returns the decompressed bytes, or None when gzip.decompress would fail or the output would exceed `limit`."""
    out = []
    total = 0
    n = len(data)
    pos = 0
    members = 0
    while True:
        if pos >= n:  # no more data (gzip.decompress stops here as well)
            break
        if n - pos < 2:
            return None
        if data[pos:pos + 2] != b'\x1f\x8b':
            return None
        if n - pos < 10:
            return None
        method, flag = data[pos + 2], data[pos + 3]
        if method != 8:
            return None
        p = pos + 10
        if flag & 4:  # FEXTRA
            if n - p < 2:
                return None
            xlen = struct.unpack('<H', data[p:p + 2])[0]
            p += 2
            if n - p < xlen:
                return None
            p += xlen
        if flag & 8:  # FNAME
            e = data.find(b'\x00', p)
            if e < 0:
                p = n
            else:
                p = e + 1
        if flag & 16:  # FCOMMENT
            e = data.find(b'\x00', p)
            if e < 0:
                p = n
            else:
                p = e + 1
        if flag & 2:  # FHCRC (read, not verified)
            if n - p < 2:
                return None
            p += 2
        if p > n:
            return None
        do = zlib.decompressobj(wbits=-zlib.MAX_WBITS)
        crc = 0
        mlen = 0
        buf = data[p:]
        while True:
            chunk = do.decompress(buf, 1 << 20)
            buf = do.unconsumed_tail
            if chunk:
                total += len(chunk)
                if total > limit:
                    return None
                crc = zlib.crc32(chunk, crc)
                mlen += len(chunk)
                out.append(chunk)
            if do.eof:
                break
            if not buf and not chunk:
                return None  # truncated stream
        rest = do.unused_data
        if len(rest) < 8:
            return None
        crc_f, len_f = struct.unpack('<II', rest[:8])
        if crc_f != (crc & 0xffffffff) or len_f != (mlen & 0xffffffff):
            return None
        data = rest[8:].lstrip(b'\x00')
        n = len(data)
        pos = 0
        members += 1
    if members == 0:
        return None
    return b''.join(out)


def _check(problem, solution):
    plaintext = problem['plaintext']
    if not isinstance(plaintext, (bytes, bytearray)):
        return False
    plaintext = bytes(plaintext)
    if not isinstance(solution, dict):
        return False
    comp = dict.get(solution, 'compressed_data')
    if not isinstance(comp, bytes):  # bytearray / memoryview / str / None are rejected
        return False
    comp = bytes.__getitem__(comp, slice(None))  # plain bytes copy (strips any bytes subclass behaviour)
    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(comp) > math.ceil(1.001 * ref_len):
        return False
    dec = _bounded_gunzip(comp, len(plaintext))
    if dec is None or dec != plaintext:
        return False
    # safety net: Python's own decoder must agree (cannot blow up: size already bounded by the check above)
    try:
        return gzip.decompress(comp) == plaintext
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False

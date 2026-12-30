"""Validator for the gzip_compression task."""

from __future__ import annotations

import gzip
import io


def is_solution(problem, solution) -> bool:
    """Validate gzip-compressed bytes: valid gzip format, lossless round-trip, size <= reference."""
    try:
        if not isinstance(problem, dict) or "plaintext" not in problem:
            return False
        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext = bytes(plaintext)

        if not isinstance(solution, dict) or "compressed_data" not in solution:
            return False
        raw_compressed = solution["compressed_data"]
        if not isinstance(raw_compressed, (bytes, bytearray)):
            return False
        compressed_data = bytes(raw_compressed)

        # 1. Valid gzip stream must be at least 18 bytes (10-byte header + 8-byte trailer)
        #    and start with the RFC 1952 gzip magic bytes 0x1f 0x8b.
        if len(compressed_data) < 18 or compressed_data[:2] != b"\x1f\x8b":
            return False

        # 2. Size check against deterministic reference compression (level 9, mtime=0).
        ref_compressed = gzip.compress(plaintext, compresslevel=9, mtime=0)
        if len(compressed_data) > len(ref_compressed):
            return False

        # 3. Bounded incremental decompression (guards against gzip bombs, verifies CRC32/ISIZE,
        #    and rejects trailing non-gzip garbage bytes).
        expected_len = len(plaintext)
        with gzip.GzipFile(fileobj=io.BytesIO(compressed_data), mode="rb") as gf:
            decompressed = gf.read(expected_len + 1)
            if len(decompressed) != expected_len or decompressed != plaintext:
                return False
            # Ensure no trailing garbage or extra data follows the gzip stream.
            extra = gf.read(1)
            if extra != b"":
                return False

        return True
    except Exception:
        return False

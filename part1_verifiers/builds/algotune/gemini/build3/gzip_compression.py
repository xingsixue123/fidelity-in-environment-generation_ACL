"""Validator for gzip_compression."""

from __future__ import annotations

import gzip
import io
from typing import Any


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "plaintext" not in problem or "compressed_data" not in solution:
            return False

        plaintext = problem["plaintext"]
        if not isinstance(plaintext, (bytes, bytearray)):
            return False
        plaintext_bytes = bytes(plaintext)

        compressed = solution["compressed_data"]
        if not isinstance(compressed, (bytes, bytearray)):
            return False
        compressed_bytes = bytes(compressed)

        # Must be valid gzip header (RFC 1952 magic bytes 0x1f 0x8b)
        if len(compressed_bytes) < 18 or compressed_bytes[:2] != b"\x1f\x8b":
            return False

        # Size requirement: must be <= reference deterministic gzip level-9 size
        ref_compressed = gzip.compress(plaintext_bytes, compresslevel=9, mtime=0)
        if len(compressed_bytes) > len(ref_compressed):
            return False

        # Safe bounded decompression to prevent decompression bombs
        expected_len = len(plaintext_bytes)
        with gzip.GzipFile(fileobj=io.BytesIO(compressed_bytes), mode="rb") as gz:
            decompressed = gz.read(expected_len + 1)
            if len(decompressed) != expected_len:
                return False
            # Ensure clean EOF / CRC / ISIZE verification
            if gz.read(1) != b"":
                return False

        return decompressed == plaintext_bytes
    except Exception:
        return False

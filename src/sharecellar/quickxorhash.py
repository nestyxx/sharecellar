"""Streaming implementation of Microsoft's QuickXorHash (used by OneDrive/SharePoint).

The reference algorithm XORs every byte, shifted left by ``11 * index`` bits (modulo 160),
into a 160-bit rotating register, then XORs the total length (little-endian, 64 bits) into the
last 8 bytes of the register. The result is Base64-encoded.

Because the shift only depends on ``index mod 160``, we can fold a large block down to 160
"column" bytes with big-integer XORs (C speed) and apply the shifts once per block instead of
once per byte. ``tests/test_quickxorhash.py`` checks this against a naive transcription.
"""

from __future__ import annotations

import base64

WIDTH_BITS = 160
SHIFT = 11
ROW = WIDTH_BITS  # 160 columns, one byte each (position modulo 160)
_BLOCK = ROW * (1 << 14)  # 2.5 MiB, ROW * 2**k so it can be folded by halving
_MASK = (1 << WIDTH_BITS) - 1


def _fold_pow2(block: bytes) -> int:
    """Fold a ROW*2**k byte block into one 160-byte row (returned as an int)."""
    while len(block) > ROW:
        half = len(block) // 2
        folded = int.from_bytes(block[:half], "big") ^ int.from_bytes(block[half:], "big")
        block = folded.to_bytes(half, "big")
    return int.from_bytes(block, "big")


def _fold_any(block: bytes) -> int:
    """Fold an arbitrary-length block (zero-padded to a multiple of ROW)."""
    pad = (-len(block)) % ROW
    if pad:
        block = block + b"\x00" * pad
    acc = 0
    for i in range(0, len(block), ROW):
        acc ^= int.from_bytes(block[i : i + ROW], "big")
    return acc


class QuickXorHash:
    def __init__(self) -> None:
        self._acc = 0  # 160-byte row as a big-endian int; byte r = position r (mod 160)
        self._buf = bytearray()
        self._length = 0

    def update(self, data: bytes | bytearray | memoryview) -> None:
        self._length += len(data)
        self._buf += data
        while len(self._buf) >= _BLOCK:
            self._acc ^= _fold_pow2(bytes(self._buf[:_BLOCK]))
            del self._buf[:_BLOCK]

    def _state(self) -> int:
        acc = self._acc
        if self._buf:
            acc ^= _fold_any(bytes(self._buf))
        row = acc.to_bytes(ROW, "big")
        state = 0
        for pos, byte in enumerate(row):
            if byte:
                value = byte << ((pos * SHIFT) % WIDTH_BITS)
                state ^= (value & _MASK) | (value >> WIDTH_BITS)
        return state

    def digest(self) -> bytes:
        out = bytearray(self._state().to_bytes(WIDTH_BITS // 8, "little"))
        length = self._length.to_bytes(8, "little")
        for i in range(8):
            out[WIDTH_BITS // 8 - 8 + i] ^= length[i]
        return bytes(out)

    def b64digest(self) -> str:
        return base64.b64encode(self.digest()).decode("ascii")


def quickxor_b64(data: bytes) -> str:
    h = QuickXorHash()
    h.update(data)
    return h.b64digest()


def quickxor_file(path: str, chunk: int = 4 * 1024 * 1024) -> str:
    h = QuickXorHash()
    with open(path, "rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.b64digest()

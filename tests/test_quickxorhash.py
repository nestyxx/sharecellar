import base64
import os
import random

from sharecellar.quickxorhash import QuickXorHash, quickxor_b64


def naive_quickxor(data: bytes) -> str:
    """Literal transcription of Microsoft's reference algorithm (bit-by-bit)."""
    width, shift = 160, 11
    state = 0
    shift_so_far = 0
    mask = (1 << width) - 1
    for b in data:
        v = b << shift_so_far
        state ^= (v & mask) | (v >> width)
        shift_so_far = (shift_so_far + shift) % width
    out = bytearray(state.to_bytes(20, "little"))
    for i, lb in enumerate(len(data).to_bytes(8, "little")):
        out[12 + i] ^= lb
    return base64.b64encode(bytes(out)).decode()


def test_empty():
    assert quickxor_b64(b"") == base64.b64encode(bytes(20)).decode()


def test_matches_naive_small_and_odd_sizes():
    rnd = random.Random(7)
    for n in (1, 2, 19, 20, 21, 159, 160, 161, 1000, 4097):
        data = rnd.randbytes(n)
        assert quickxor_b64(data) == naive_quickxor(data), n


def test_matches_naive_across_block_boundary():
    data = os.urandom(160 * (1 << 14) * 2 + 12345)  # > 2 internal blocks + tail
    assert quickxor_b64(data) == naive_quickxor(data)


def test_streaming_in_odd_chunks_equals_oneshot():
    data = os.urandom(3_000_000)
    h = QuickXorHash()
    pos = 0
    rnd = random.Random(1)
    while pos < len(data):
        step = rnd.randint(1, 700_000)
        h.update(data[pos : pos + step])
        pos += step
    assert h.b64digest() == quickxor_b64(data)

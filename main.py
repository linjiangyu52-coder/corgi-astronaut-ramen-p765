#!/usr/bin/env python3
"""Slurp Force Maximum: The Whole Cup Is Coming With It.

Entry for the make.fun competition "Corgi Astronaut Slurping Ramen in
Zero Gravity": a cheerful corgi in a tiny astronaut suit floats beside
a round station window over Earth and slurps its ramen so hard that the
whole cup, the egg and the shrimp are pulled through the air toward it.

Running this program validates the bundled picture (a whole JPEG,
1024x1024, under the 1 MiB gate) and writes it to /output/entry.png.
Only the Python standard library is used, so it runs anywhere.
"""

import hashlib
import os
import struct
import tempfile
from pathlib import Path

TITLE = "Slurp Force Maximum: The Whole Cup Is Coming With It"
SOURCE = Path(__file__).resolve().parent / "corgi.jpg"
DEFAULT_OUTPUT = Path("/output/entry.png")
MAX_BYTES = 1_048_576  # the gate's 1 MiB cap
MAX_SIDE = 1024  # the gate's per-side pixel cap

# JPEG start-of-frame markers that carry the image dimensions.
_SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
# Markers with no length field and no payload.
_STANDALONE = {0x01, 0xD8, 0xD9} | set(range(0xD0, 0xD8))


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) parsed from a JPEG's frame header."""
    if len(data) < 4 or data[0] != 0xFF or data[1] != 0xD8:
        raise ValueError("entry picture is not a JPEG (missing SOI marker)")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError(f"corrupt JPEG: expected marker at byte {pos}")
        marker = data[pos + 1]
        if marker in _STANDALONE:
            pos += 2
            continue
        (segment_length,) = struct.unpack_from(">H", data, pos + 2)
        if segment_length < 2 or pos + 2 + segment_length > len(data):
            raise ValueError("corrupt JPEG: segment runs past end of file")
        if marker in _SOF_MARKERS:
            height, width = struct.unpack_from(">HH", data, pos + 5)
            return width, height
        if marker == 0xDA:  # start of scan: no frame header was found
            break
        pos += 2 + segment_length
    raise ValueError("corrupt JPEG: no frame header found")


def load_entry() -> bytes:
    """Read the bundled picture and check it against the gate."""
    if not SOURCE.is_file():
        raise SystemExit(f"missing entry picture: {SOURCE}")
    data = SOURCE.read_bytes()
    if not data:
        raise SystemExit("entry picture is empty")
    if len(data) > MAX_BYTES:
        raise SystemExit(
            f"entry picture is {len(data)} bytes, over the {MAX_BYTES} cap")
    if data[-2:] != b"\xff\xd9":
        raise SystemExit("entry picture is truncated (missing EOI marker)")
    width, height = jpeg_dimensions(data)
    if width > MAX_SIDE or height > MAX_SIDE:
        raise SystemExit(
            f"entry picture is {width}x{height}, over the {MAX_SIDE}px cap")
    return data


def output_path() -> Path:
    override = os.environ.get("ENTRY_OUTPUT")
    return Path(override) if override else DEFAULT_OUTPUT


def write_atomically(destination: Path, data: bytes) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=destination.parent, prefix=".entry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, destination)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def main() -> None:
    data = load_entry()
    destination = output_path()
    write_atomically(destination, data)
    width, height = jpeg_dimensions(data)
    digest = hashlib.sha256(data).hexdigest()
    print(f"{TITLE}")
    print(f"wrote {destination}: {width}x{height} JPEG, "
          f"{len(data)} bytes, sha256 {digest}")


if __name__ == "__main__":
    main()

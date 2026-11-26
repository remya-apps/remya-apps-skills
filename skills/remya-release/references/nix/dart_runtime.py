"""Separate Dart's Linux executable and appended snapshot before ELF patching."""

from pathlib import Path
import struct
import sys


def split_executable(executable):
    data = executable.read_bytes()
    offset, magic = struct.unpack("<QQ", data[-16:])
    if magic != 0xF6F6DCDC or not 0 < offset < len(data) - 16 or data[offset:offset + 4] != b"\x7fELF":
        raise ValueError(f"{executable} does not contain a Dart AOT snapshot")
    return data[:offset], data[offset:-16]


if __name__ == "__main__":
    executable, destination = map(Path, sys.argv[1:])
    runtime, snapshot = split_executable(executable)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "dartaotruntime").write_bytes(runtime)
    (destination / "dartaotruntime").chmod(0o755)
    (destination / "remya.aot").write_bytes(snapshot)

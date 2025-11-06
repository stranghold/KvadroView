"""Utility to dump APP segments from a DJI thermal JPEG."""

from pathlib import Path
import struct
import sys


def dump_segments(image_path: Path, output_dir: Path) -> None:
    """Extracts APP segments from a JPEG and writes them to files."""
    if not image_path.exists():
        print(f"File not found: {image_path}")
        return

    output_dir.mkdir(parents=True, exist_ok=True)

    with image_path.open('rb') as f:
        data = f.read()

    segments = []
    pos = 0
    while pos < len(data) - 1:
        if data[pos] == 0xFF and pos + 1 < len(data):
            marker = data[pos + 1]
            if marker == 0xD9:  # End of image
                break

            if 0xE0 <= marker <= 0xEF:  # APPn
                if pos + 4 > len(data):
                    break
                length = struct.unpack('>H', data[pos + 2 : pos + 4])[0]
                seg_start = pos + 4
                seg_end = seg_start + length - 2
                seg_data = data[seg_start:seg_end]
                segments.append((marker, pos, length, seg_data))
                pos = seg_end
                continue

            if marker in (0xFE, 0xDB, 0xC0, 0xC4, 0xDA):
                if pos + 4 > len(data):
                    break
                length = struct.unpack('>H', data[pos + 2 : pos + 4])[0]
                pos += 2 + length
                continue

        pos += 1

    print(f"Total APP segments: {len(segments)}")

    counter = {}
    for marker, position, length, seg_data in segments:
        app_num = marker - 0xE0
        counter.setdefault(app_num, 0)
        counter[app_num] += 1
        filename = f"APP{app_num}_{counter[app_num]:02d}_pos{position}.bin"
        (output_dir / filename).write_bytes(seg_data)

    for app_num, count in sorted(counter.items()):
        print(f"APP{app_num}: {count}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python dump_segments.py <image_path> <output_dir>")
        raise SystemExit(1)

    dump_segments(Path(sys.argv[1]), Path(sys.argv[2]))


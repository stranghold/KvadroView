"""Inspect DJI APP segment files for calibration data."""

from pathlib import Path
import struct


def print_floats(path: Path, count: int = 16) -> None:
    data = path.read_bytes()
    words = min(len(data) // 4, count)
    floats = struct.unpack(f"<{words}f", data[: words * 4])
    print(f"{path.name}: first {words} floats ->")
    print(floats)


def main() -> None:
    base = Path("analysis_segments")
    if not base.exists():
        print("analysis_segments directory not found")
        return

    # Inspect APP4 block (contains iirp header)
    app4 = base / "APP4_01_pos683946.bin"
    if app4.exists():
        data = app4.read_bytes()
        print(f"APP4 size: {len(data)}")
        print(f"APP4 header: {data[:8]}")
        print_floats(app4)

    # Inspect aggregated APP3 radiometric data
    app3_files = sorted(base.glob("APP3_*_pos*.bin"), key=lambda p: int(p.name.split('_')[1]))
    if app3_files:
        import numpy as np

        arrays = [np.frombuffer(p.read_bytes(), dtype='<u2') for p in app3_files]
        raw = np.concatenate(arrays)
        print(f"Radiometric array length: {raw.size}")
        print(f"Raw min/max/mean: {raw.min()} / {raw.max()} / {raw.mean():.2f}")
        percentiles = np.percentile(raw, [0, 1, 10, 50, 90, 99, 100])
        print("Percentiles (0,1,10,50,90,99,100):", percentiles)



if __name__ == "__main__":
    main()


"""Analyse raw radiometric values and attempt linear fit."""

from pathlib import Path
import numpy as np


def load_radiometric_values(base: Path) -> np.ndarray:
    files = sorted(base.glob("APP3_*_pos*.bin"), key=lambda p: int(p.name.split('_')[1]))
    arrays = [np.frombuffer(fp.read_bytes(), dtype="<u2") for fp in files]
    return np.concatenate(arrays)


def main() -> None:
    base = Path("analysis_segments")
    if not base.exists():
        print("analysis_segments not found. Run dump_segments first.")
        return

    raw = load_radiometric_values(base)
    print(f"Raw shape: {raw.shape}, min: {raw.min()}, max: {raw.max()}, mean: {raw.mean():.2f}")

    # Approximate fit using observed min/max from DJI Thermal Analysis Tool 3 screenshot
    observed_raw = np.array([raw.min(), raw.max()], dtype=np.float64)
    observed_temp = np.array([-5.3, 21.5], dtype=np.float64)
    slope, intercept = np.linalg.lstsq(
        np.vstack([observed_raw, np.ones_like(observed_raw)]).T,
        observed_temp,
        rcond=None,
    )[0]
    print(f"Approx linear fit: slope={slope:.6f}, intercept={intercept:.3f}")
    for sample in [raw.min(), raw.mean(), raw.max()]:
        print(f"  raw {sample} -> temp {slope*sample + intercept:.2f}°C")


if __name__ == "__main__":
    main()


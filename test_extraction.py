"""Тест извлечения данных"""
import sys
from pathlib import Path

print(f"Current dir: {Path.cwd()}")
print(f"Files in УМПШ new термо:")
for f in Path("УМПШ new термо").glob("*.JPG"):
    print(f"  {f.name}")
    break

from thermal_layer_extractor import ThermalLayerExtractor

extractor = ThermalLayerExtractor()
test_file = Path("УМПШ new термо/DJI_20251021103203_0001_T.JPG")

print(f"\nTesting: {test_file}")
print(f"Exists: {test_file.exists()}")

if test_file.exists():
    df = extractor.extract_sampled_layer(test_file, sample_rate=100)
    print(f"\nExtracted {len(df)} points")
    if len(df) > 0:
        print(df[['pixel_x', 'pixel_y', 'temperature', 'latitude', 'longitude']].head())
else:
    print("File not found!")










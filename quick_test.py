"""Быстрый тест обработки"""
from thermal_layer_extractor import process_multiple_images
import os

os.chdir('c:/1/KvadroView')

print("Processing УМПШ new термо...")
df = process_multiple_images("УМПШ new термо", sample_rate=100)

print(f"\nResult: {len(df)} points extracted")
if len(df) > 0:
    print("\nFirst points:")
    print(df[['filename', 'pixel_x', 'pixel_y', 'temperature', 'latitude', 'longitude']].head(10))
    
    # Статистика
    print(f"\nStatistics:")
    print(f"  Total points: {len(df)}")
    print(f"  With GPS: {df['latitude'].notna().sum()}")
    print(f"  Avg temp: {df['temperature'].mean():.2f}C")
    print(f"  Min temp: {df['temperature'].min():.2f}C")
    print(f"  Max temp: {df['temperature'].max():.2f}C")
else:
    print("No data extracted!")










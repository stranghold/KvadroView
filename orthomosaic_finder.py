"""Находит ортофотопланы для использования как подложка"""
import os
from pathlib import Path
import rasterio
from rasterio.transform import from_bounds
import json

def find_orthomosaic_tiles():
    """Находит все TIFF файлы ортофотоплана"""
    tiles = []
    
    for root, dirs, files in os.walk('.'):
        for file in files:
            if file.startswith('tile-') and file.endswith('.tif'):
                full_path = os.path.join(root, file)
                
                try:
                    with rasterio.open(full_path) as src:
                        bounds = src.bounds
                        tiles.append({
                            'path': full_path,
                            'bounds': {
                                'west': bounds.left,
                                'south': bounds.bottom,
                                'east': bounds.right,
                                'north': bounds.top
                            },
                            'width': src.width,
                            'height': src.height,
                            'crs': str(src.crs)
                        })
                except Exception as e:
                    print(f"Error reading {full_path}: {e}")
    
    return tiles

if __name__ == "__main__":
    tiles = find_orthomosaic_tiles()
    
    print(f"Найдено {len(tiles)} ортофотопланов:")
    for tile in tiles:
        print(f"\n  {tile['path']}")
        print(f"  Размер: {tile['width']}x{tile['height']}")
        print(f"  Границы: {tile['bounds']}")
        print(f"  CRS: {tile['crs']}")
    
    # Сохраняем метаданные
    with open('orthomosaic_tiles.json', 'w', encoding='utf-8') as f:
        json.dump(tiles, f, indent=2, ensure_ascii=False)
    
    print(f"\nМетаданные сохранены в orthomosaic_tiles.json")










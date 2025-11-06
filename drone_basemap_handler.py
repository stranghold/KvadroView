"""
Обработка ортофотоплана с дрона для использования в качестве подложки карты
"""

from pathlib import Path
import cv2
import numpy as np
import rasterio
from rasterio.transform import from_bounds
import folium
from PIL import Image
import os


class DroneBasemapHandler:
    """Обработчик ортофотоплана с дрона"""
    
    def __init__(self):
        self.basemap_path = None
        self.geotransform = None
        
    def load_orthomosaic(self, path: Path):
        """
        Загружает ортофотоплан (GeoTIFF или PNG с GPS метаданными)
        
        Args:
            path: Путь к файлу ортофотоплана
        """
        self.basemap_path = path
        
        # Пытаемся загрузить как GeoTIFF
        try:
            with rasterio.open(path) as src:
                self.transform = src.transform
                self.crs = src.crs
                self.width = src.width
                self.height = src.height
                self.bounds = src.bounds
                print(f"✓ Loaded orthomosaic: {path}")
                print(f"  CRS: {self.crs}")
                print(f"  Bounds: {self.bounds}")
                print(f"  Size: {self.width}x{self.height}")
                return True
        except Exception as e:
            print(f"Not a GeoTIFF: {e}")
            
        return False
    
    def create_folium_overlay(self, folium_map, image_path: str = None):
        """
        Добавляет ортофотоплан как overlay на folium карту
        
        Args:
            folium_map: Объект folium.Map
            image_path: Путь к изображению ортофотоплана
        """
        if not self.bounds:
            return
            
        image_path = image_path or self.basemap_path
        
        # Добавляем ImageOverlay
        folium.raster_layers.ImageOverlay(
            image=image_path,
            bounds=[
                [self.bounds.bottom, self.bounds.left],
                [self.bounds.top, self.bounds.right]
            ],
            opacity=0.7,
            name='Ортофотоплан с дрона'
        ).add_to(folium_map)
        
        print("✓ Added drone orthomosaic as overlay")
    
    def find_orthomosaic_files(self, base_dir: str = "."):
        """
        Ищет файлы ортофотоплана в директории
        
        Args:
            base_dir: Базовая директория для поиска
            
        Returns:
            List[Path]: Список найденных файлов ортофотоплана
        """
        found_files = []
        
        # Ищем в стандартных местах Metashape
        patterns = [
            "**/*orthomosaic*.tif",
            "**/*orthomosaic*.tiff",
            "**/*ortho*.tif",
            "**/*ortho*.tiff",
            "**/tile-0-0.tif"
        ]
        
        for pattern in patterns:
            for path in Path(base_dir).glob(pattern):
                if path.exists():
                    found_files.append(path)
                    print(f"Found orthomosaic: {path}")
        
        return found_files


def add_drone_basemap_to_map(folium_map, orthomosaic_path: str = None, bounds: list = None):
    """
    Добавляет подложку с дрона на карту
    
    Args:
        folium_map: Объект folium.Map
        orthomosaic_path: Путь к файлу ортофотоплана
        bounds: [[lat_min, lon_min], [lat_max, lon_max]]
    """
    handler = DroneBasemapHandler()
    
    # Ищем ортофотоплан
    if orthomosaic_path and Path(orthomosaic_path).exists():
        handler.load_orthomosaic(Path(orthomosaic_path))
        handler.create_folium_overlay(folium_map)
    else:
        # Ищем автоматически
        found = handler.find_orthomosaic_files()
        if found:
            handler.load_orthomosaic(found[0])
            handler.create_folium_overlay(folium_map, bounds=bounds)


if __name__ == "__main__":
    # Тест поиска ортофотоплана
    handler = DroneBasemapHandler()
    found = handler.find_orthomosaic_files("УМПШ облет 21.10.2025")
    print(f"Found {len(found)} orthomosaic files")










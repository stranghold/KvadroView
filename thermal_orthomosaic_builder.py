"""Создание ортофотоплана термальных изображений по GPS координатам"""
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Tuple

from dji_thermal_parser import DJIThermalParser
from thermal_color_calibrator import ThermalColorCalibrator
from PIL import Image

try:
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import Affine
    from pyproj import Transformer, CRS
    RASTERIO_AVAILABLE = True
except ImportError:
    RASTERIO_AVAILABLE = False
    print("WARNING: rasterio not available. Orthomosaic building disabled.")


def read_gps(path: Path) -> Optional[Tuple[float, float, float]]:
    """Читает GPS координаты из EXIF"""
    try:
        from dji_thermal_parser import DJIThermalParser
        parser = DJIThermalParser()
        meta = parser.extract_metadata_with_temps(path)
        
        lat = meta.get('latitude')
        lon = meta.get('longitude')
        alt = meta.get('altitude', 100.0)
        
        if lat and lon:
            return (lat, lon, alt)
    except Exception as e:
        print(f"WARNING: Failed to read GPS from {path.name}: {e}")
    return None


def ll_to_utm_proj(lat: float, lon: float) -> CRS:
    """Определяет UTM зону и создает CRS"""
    zone = int((lon + 180) / 6) + 1
    return CRS.from_epsg(32600 + zone if lat >= 0 else 32700 + zone)


class ThermalOrthomosaicBuilder:
    """Создание ортофотоплана термальных изображений по GPS координатам"""
    
    def __init__(self, color_mapping: Optional[Dict] = None):
        self.parser = DJIThermalParser()
        self.calibrator = ThermalColorCalibrator()
        self.color_mapping = color_mapping
        
        if not RASTERIO_AVAILABLE:
            raise ImportError("rasterio and pyproj are required for orthomosaic building")
    
    def build_thermal_orthomosaic(self, image_dir: Path, output_path: Path,
                                 hfov_deg: float = 57.0, vfov_deg: float = 44.0,
                                 color_mapping: Optional[Dict] = None) -> Optional[Path]:
        """
        Создает ортофотоплан из всех термальных изображений
        
        Args:
            image_dir: Директория с термальными фото
            output_path: Путь для сохранения ортофотоплана (.tif)
            hfov_deg: Горизонтальное поле зрения в градусах
            vfov_deg: Вертикальное поле зрения в градусах
            color_mapping: Маппинг цветов для калибровки (опционально)
        
        Returns:
            Путь к созданному ортофотоплану или None при ошибке
        """
        if color_mapping:
            self.color_mapping = color_mapping
        
        print(f"Building thermal orthomosaic from: {image_dir}")
        
        # Находим все термальные изображения
        images = sorted(image_dir.glob('*_T.JPG'))
        if not images:
            print("ERROR: No *_T.JPG images found")
            return None
        
        print(f"Found {len(images)} thermal images")
        
        # Читаем GPS координаты всех кадров
        gps_list = []
        for p in images:
            gps = read_gps(p)
            if gps is None:
                continue
            gps_list.append((p, *gps))
        
        if not gps_list:
            print("ERROR: No GPS data found in images")
            return None
        
        print(f"Extracted GPS coordinates from {len(gps_list)} images")
        
        # Определяем UTM зону по первому кадру
        first_lat, first_lon = gps_list[0][1], gps_list[0][2]
        proj = ll_to_utm_proj(first_lat, first_lon)
        transformer = Transformer.from_crs('EPSG:4326', proj, always_xy=True)
        
        # Вычисляем GSD (Ground Sample Distance) и охват
        hfov = np.deg2rad(hfov_deg)
        vfov = np.deg2rad(vfov_deg)
        w_px, h_px = 640, 512  # Размеры термального изображения DJI
        
        centers_xy = []
        gsd_list = []
        
        for p, lat, lon, alt in gps_list:
            x, y = transformer.transform(lon, lat)
            centers_xy.append((x, y, alt))
            width_m = 2.0 * alt * np.tan(hfov / 2.0)
            gsd = width_m / w_px
            gsd_list.append(gsd)
        
        cell = float(np.median(gsd_list))
        print(f"GSD (Ground Sample Distance): {cell:.3f} m/pixel")
        
        # Определяем границы мозаики
        minx = min(x for x, y, a in centers_xy) - w_px * cell
        maxx = max(x for x, y, a in centers_xy) + w_px * cell
        miny = min(y for x, y, a in centers_xy) - h_px * cell
        maxy = max(y for x, y, a in centers_xy) + h_px * cell
        
        width = int(np.ceil((maxx - minx) / cell))
        height = int(np.ceil((maxy - miny) / cell))
        
        print(f"Mosaic size: {width}x{height} pixels")
        print(f"Coverage: {(maxx - minx) / 1000:.1f} x {(maxy - miny) / 1000:.1f} km")
        
        transform_dst = Affine(cell, 0, minx, 0, -cell, maxy)
        
        # Мозаика для накопления данных
        mosaic_sum = np.zeros((height, width, 3), dtype=np.float32)  # RGB
        mosaic_cnt = np.zeros((height, width), dtype=np.uint16)
        
        # Обрабатываем каждый кадр
        print("Reprojecting images into mosaic...")
        from tqdm import tqdm
        
        for p, lat, lon, alt in tqdm(gps_list, desc="Processing"):
            # Извлекаем температурные данные
            temps = self.parser.extract_temperature_array(p)
            
            if temps is None:
                continue
            
            # Применяем калибровку цветов
            if self.color_mapping:
                colored = self.calibrator._temperature_to_color(temps, self.color_mapping)
            else:
                # Без калибровки - используем стандартную цветовую схему
                colored = self._temp_to_default_color(temps)
            
            # Вычисляем геотрансформацию для этого кадра
            width_m = 2.0 * alt * np.tan(hfov / 2.0)
            height_m = 2.0 * alt * np.tan(vfov / 2.0)
            px = width_m / w_px
            py = height_m / h_px
            
            x, y = transformer.transform(lon, lat)
            transform_src = Affine(px, 0, x - (w_px * px) / 2.0, 
                                  0, -py, y + (h_px * py) / 2.0)
            
            # Репроектируем в мозаику
            dst_tmp = np.full((height, width, 3), np.nan, dtype=np.float32)
            
            for band in range(3):
                reproject(
                    source=colored[:, :, band].astype(np.float32),
                    destination=dst_tmp[:, :, band],
                    src_transform=transform_src,
                    src_crs=proj,
                    dst_transform=transform_dst,
                    dst_crs=proj,
                    resampling=Resampling.bilinear,
                    src_nodata=np.nan,
                    dst_nodata=np.nan,
                )
            
            # Накопление данных
            mask = ~np.isnan(dst_tmp[:, :, 0])
            for band in range(3):
                mosaic_sum[:, :, band][mask] += dst_tmp[:, :, band][mask]
            mosaic_cnt[mask] += 1
        
        # Усреднение
        mosaic = np.full_like(mosaic_sum, np.nan)
        ok = mosaic_cnt > 0
        
        for band in range(3):
            mosaic[:, :, band][ok] = mosaic_sum[:, :, band][ok] / mosaic_cnt[ok]
        
        # Конвертируем в uint8
        mosaic_normalized = np.clip(mosaic, 0, 255).astype(np.uint8)
        
        # Сохраняем GeoTIFF
        print(f"Saving orthomosaic to: {output_path}")
        
        with rasterio.open(
            output_path,
            'w',
            driver='GTiff',
            height=height,
            width=width,
            count=3,
            dtype=mosaic_normalized.dtype,
            crs=proj,
            transform=transform_dst,
            compress='lzw'
        ) as dst:
            for band in range(3):
                dst.write(mosaic_normalized[:, :, band], band + 1)
        
        print(f"Orthomosaic saved successfully!")
        print(f"  Size: {width}x{height} pixels")
        print(f"  GSD: {cell:.3f} m/pixel")
        print(f"  CRS: {proj}")
        
        return output_path
    
    def _temp_to_default_color(self, temp_array: np.ndarray) -> np.ndarray:
        """Преобразует температуры в цветное изображение без калибровки"""
        h, w = temp_array.shape
        colored = np.zeros((h, w, 3), dtype=np.uint8)
        
        min_temp = np.min(temp_array)
        max_temp = np.max(temp_array)
        
        normalized = (temp_array - min_temp) / (max_temp - min_temp + 1e-10)
        normalized = np.clip(normalized, 0, 1)
        
        # Простая цветовая схема: синий → зеленый → желтый → красный
        colored[:, :, 0] = (normalized * 255).astype(np.uint8)  # Red
        colored[:, :, 1] = ((1 - normalized) * 255).astype(np.uint8)  # Green
        colored[:, :, 2] = 0  # Blue
        
        return colored


if __name__ == "__main__":
    # Setup UTF-8 encoding for main script
    from encoding_utils import setup_utf8_encoding
    import sys
    setup_utf8_encoding()
    
    # Тест создания ортофотоплана
    if not RASTERIO_AVAILABLE:
        print("ERROR: rasterio and pyproj are required")
        sys.exit(1)
    
    builder = ThermalOrthomosaicBuilder()
    
    input_dir = Path("DCIM/DJI_202511031507_003_LiveMissionRec")
    output_path = input_dir / "processed" / "orthomosaic" / "thermal_orthomosaic.tif"
    
    if input_dir.exists():
        # Создаем калибровку цветов
        calibrator = ThermalColorCalibrator()
        reference_temps = {
            'deep_purple': -3.4,
            'purple': -2.7,
            'orange': 15.0,
            'yellow': 18.0
        }
        reference_image = input_dir / "DJI_20251103152419_0007_T.JPG"
        color_mapping = calibrator.calibrate_from_reference(reference_image, reference_temps)
        
        # Создаем ортофотоплан
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result = builder.build_thermal_orthomosaic(input_dir, output_path, color_mapping=color_mapping)
        
        if result:
            print(f"\nSuccess! Orthomosaic saved to: {result}")
    else:
        print(f"Directory not found: {input_dir}")


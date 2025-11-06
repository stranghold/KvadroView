"""
Thermal Layer Extractor - Извлечение термальных слоев с координатами точек
Модуль для извлечения температурных данных по каждой точке изображения с GPS координатами
"""

import numpy as np
import exifread
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from PIL import Image
import pandas as pd
from tqdm import tqdm
from dji_thermal_parser import DJIThermalParser


class ThermalLayerExtractor:
    """Извлечение термальных слоев с координатами каждой точки"""
    
    def __init__(self):
        self.parser = DJIThermalParser()
        
    def extract_layer_with_coordinates(self, image_path: Path) -> pd.DataFrame:
        """
        Извлекает термальный слой с GPS координатами для каждой точки
        
        Returns:
            DataFrame с колонками: x, y, temperature, latitude, longitude, pixel_x, pixel_y
        """
        # Получаем массив температур
        temp_array = self.parser.extract_temperature_array(image_path)
        
        if temp_array is None:
            return pd.DataFrame()
        
        # Получаем GPS метаданные
        gps_data = self._extract_gps_metadata(image_path)
        
        if not gps_data or 'latitude' not in gps_data or 'longitude' not in gps_data:
            print(f"WARNING: GPS данные не найдены для {image_path.name}")
            return pd.DataFrame()
        
        # Получаем размеры изображения
        with Image.open(image_path) as img:
            img_width, img_height = img.size
        
        # Вычисляем разрешение (примерная высота полета)
        altitude = gps_data.get('altitude', 100)  # по умолчанию 100м
        
        # Создаем DataFrame с координатами каждой точки
        points = []
        
        for y in range(temp_array.shape[0]):
            for x in range(temp_array.shape[1]):
                temp = temp_array[y, x]
                
                # Вычисляем GPS координаты для этого пикселя
                # Простой билинейная интерполяция
                lat, lon = self._pixel_to_gps(
                    x, y, 
                    temp_array.shape[1], temp_array.shape[0],
                    gps_data,
                    altitude
                )
                
                points.append({
                    'pixel_x': x,
                    'pixel_y': y,
                    'temperature': float(temp),
                    'latitude': lat,
                    'longitude': lon,
                    'image_width': temp_array.shape[1],
                    'image_height': temp_array.shape[0]
                })
        
        df = pd.DataFrame(points)
        
        return df
    
    def extract_layer_corrected(self, image_path: Path, 
                                geotransform: Optional[Tuple] = None) -> pd.DataFrame:
        """
        Извлекает термальный слой с корректным геотегированием
        
        Args:
            image_path: Путь к изображению
            geotransform: Геотрансформация (min_x, pixel_width, rotation, min_y, rotation, pixel_height)
                          Если None, будет попытка получить из EXIF или RFM
        """
        # Получаем массив температур
        temp_array = self.parser.extract_temperature_array(image_path)
        
        if temp_array is None:
            return pd.DataFrame()
        
        # Получаем GPS метаданные
        gps_data = self._extract_gps_metadata(image_path)
        
        # Если geotransform не предоставлен, вычисляем из GPS данных
        if geotransform is None:
            geotransform = self._compute_geotransform(gps_data, temp_array.shape)
        
        points = []
        
        for y in range(temp_array.shape[0]):
            for x in range(temp_array.shape[1]):
                temp = temp_array[y, x]
                
                # Преобразуем пиксель в координаты
                lon = geotransform[0] + x * geotransform[1] + y * geotransform[2]
                lat = geotransform[3] + x * geotransform[4] + y * geotransform[5]
                
                points.append({
                    'pixel_x': int(x),
                    'pixel_y': int(y),
                    'temperature': float(temp),
                    'latitude': float(lat),
                    'longitude': float(lon)
                })
        
        df = pd.DataFrame(points)
        return df
    
    def extract_hot_areas(self, image_path: Path, threshold: float = None) -> pd.DataFrame:
        """
        Извлекает только горячие области с координатами
        
        Args:
            image_path: Путь к изображению
            threshold: Порог температуры (если None, используется 90 перцентиль)
        """
        # Получаем полный слой
        df = self.extract_layer_with_coordinates(image_path)
        
        if len(df) == 0:
            return df
        
        if threshold is None:
            threshold = df['temperature'].quantile(0.9)
        
        # Фильтруем горячие точки
        hot_df = df[df['temperature'] >= threshold].copy()
        
        return hot_df
    
    def extract_sampled_layer(self, image_path: Path, sample_rate: int = 10) -> pd.DataFrame:
        """
        Извлекает термальный слой с подвыборкой точек
        
        Args:
            image_path: Путь к изображению
            sample_rate: Кратность выборки (каждый N-й пиксель)
        """
        # Получаем массив температур
        temp_array = self.parser.extract_temperature_array(image_path)
        
        if temp_array is None:
            return pd.DataFrame()
        
        # Получаем GPS метаданные
        gps_data = self._extract_gps_metadata(image_path)
        
        points = []
        
        # Подвыборка пикселей
        for y in range(0, temp_array.shape[0], sample_rate):
            for x in range(0, temp_array.shape[1], sample_rate):
                temp = temp_array[y, x]
                
                lat, lon = self._pixel_to_gps(
                    x, y,
                    temp_array.shape[1], temp_array.shape[0],
                    gps_data,
                    gps_data.get('altitude', 100)
                )
                
                points.append({
                    'pixel_x': int(x),
                    'pixel_y': int(y),
                    'temperature': float(temp),
                    'latitude': float(lat),
                    'longitude': float(lon)
                })
        
        df = pd.DataFrame(points)
        return df
    
    def _extract_gps_metadata(self, image_path: Path) -> Dict:
        """Извлекает GPS метаданные из EXIF"""
        metadata = {}
        
        with open(image_path, 'rb') as f:
            tags = exifread.process_file(f, details=True)
            
            if 'GPS GPSLatitude' in tags and 'GPS GPSLatitudeRef' in tags:
                lat = self._parse_gps_coordinate(
                    tags['GPS GPSLatitude'],
                    tags['GPS GPSLatitudeRef']
                )
                metadata['latitude'] = lat
                
            if 'GPS GPSLongitude' in tags and 'GPS GPSLongitudeRef' in tags:
                lon = self._parse_gps_coordinate(
                    tags['GPS GPSLongitude'],
                    tags['GPS GPSLongitudeRef']
                )
                metadata['longitude'] = lon
            
            if 'GPS GPSAltitude' in tags:
                try:
                    alt_val = tags['GPS GPSAltitude']
                    if hasattr(alt_val, 'num') and hasattr(alt_val, 'den'):
                        metadata['altitude'] = float(alt_val.num) / float(alt_val.den)
                    else:
                        metadata['altitude'] = float(str(alt_val))
                except:
                    metadata['altitude'] = 100.0  # default
            
            if 'EXIF DateTimeOriginal' in tags:
                metadata['timestamp'] = str(tags['EXIF DateTimeOriginal'])
        
        return metadata
    
    def _parse_gps_coordinate(self, coord_tag, ref_tag):
        """Парсит GPS координату"""
        def safe_float(val):
            """Безопасное преобразование в float"""
            try:
                if isinstance(val, (int, float)):
                    return float(val)
                if isinstance(val, str):
                    # Обрабатываем дроби вида "23038/125"
                    if '/' in val:
                        parts = val.split('/')
                        if len(parts) == 2:
                            return float(parts[0].strip()) / float(parts[1].strip())
                    return float(val)
                # exifread возвращает значения как Ratio объекты
                if hasattr(val, 'num') and hasattr(val, 'den'):
                    return float(val.num) / float(val.den)
            except:
                return 0.0
            return 0.0
        
        try:
            values = coord_tag.values
            ref_tag_value = ref_tag.values if hasattr(ref_tag, 'values') else ref_tag
            
            # exifread возвращает список из Rational объектов
            if isinstance(values, (list, tuple)) and len(values) >= 3:
                # Парсим каждое значение
                degrees_val = values[0]
                minutes_val = values[1]
                seconds_val = values[2]
                
                # Получаем числовое значение
                def get_decimal(val):
                    if isinstance(val, str):
                        if '/' in val:
                            parts = val.split('/')
                            return float(parts[0]) / float(parts[1])
                        return float(val)
                    # Ratio объект из exifread
                    if hasattr(val, 'num') and hasattr(val, 'den'):
                        return float(val.num) / float(val.den)
                    return float(val)
                
                degrees = get_decimal(degrees_val)
                minutes = get_decimal(minutes_val)
                seconds = get_decimal(seconds_val)
                
                coord = degrees + minutes/60.0 + seconds/3600.0
                
                if ref_tag_value == 'S' or ref_tag_value == 'W':
                    coord = -coord
                    
                return coord
        except Exception as e:
            print(f"GPS parse error: {e}")
            import traceback
            traceback.print_exc()
        return None
    
    def _pixel_to_gps(self, pixel_x: int, pixel_y: int, 
                       img_width: int, img_height: int,
                       gps_data: Dict, altitude: float = 100) -> Tuple[float, float]:
        """
        Преобразует координаты пикселя в GPS координаты
        
        Простая модель: предполагаем, что изображение центрировано на GPS координатах
        и используем примерно 90 градусов поле зрения
        """
        # Центр изображения
        center_x = img_width / 2
        center_y = img_height / 2
        
        # Смещение от центра
        dx = pixel_x - center_x
        dy = pixel_y - center_y
        
        # Простая геометрия камеры DJI Mavic 3T
        # Поле зрения примерно 55 градусов для термальной камеры
        fov = 55  # градусов
        pixel_size = 17e-6  # метров (примерно для DJI)
        
        # Вычисляем масштаб (метров на пиксель)
        scale = altitude * np.tan(np.radians(fov / 2)) * 2 / img_width
        
        # Смещение в метрах
        offset_x = dx * scale
        offset_y = dy * scale
        
        # Конвертируем метры в градусы
        lat_offset = offset_y / 111000  # приблизительно метры на градус широты
        lon_offset = offset_x / (111000 * np.cos(np.radians(gps_data['latitude'])))
        
        # Итоговые координаты
        lat = gps_data['latitude'] + lat_offset
        lon = gps_data['longitude'] + lon_offset
        
        return lat, lon
    
    def _compute_geotransform(self, gps_data: Dict, shape: Tuple) -> Tuple:
        """
        Вычисляет geotransform из GPS данных
        
        Формат: (min_x, pixel_width, rotation_x, max_y, rotation_y, pixel_height)
        """
        if not gps_data or 'latitude' not in gps_data:
            return (0, 1, 0, 0, 0, -1)  # дефолтная трансформация
        
        # Простая модель для DJI Mavic 3T
        altitude = gps_data.get('altitude', 100)
        fov = 55  # градусов
        
        # Размер пикселя в метрах
        height, width = shape
        pixel_size = altitude * np.tan(np.radians(fov / 2)) * 2 / width
        
        # Масштабы в градусах
        lat_scale = pixel_size / 111000
        lon_scale = pixel_size / (111000 * np.cos(np.radians(gps_data['latitude'])))
        
        # Центр изображения
        center_lat = gps_data['latitude']
        center_lon = gps_data['longitude']
        
        # Min координаты (верхний левый угол)
        min_lat = center_lat + (height / 2) * lat_scale
        min_lon = center_lon - (width / 2) * lon_scale
        
        geotransform = (
            min_lon,  # min x (longitude)
            lon_scale,  # pixel width
            0,  # rotation x
            min_lat,  # max y (latitude) - т.к. y идет сверху вниз
            0,  # rotation y
            -lat_scale  # pixel height (отрицательный, т.к. latitude увеличивается вниз)
        )
        
        return geotransform


def process_multiple_images(image_dir: str, output_csv: str = "thermal_layers.csv", sample_rate: int = 20) -> pd.DataFrame:
    """
    Обрабатывает несколько термальных изображений и извлекает слои
    
    Args:
        image_dir: Директория с изображениями
        output_csv: Выходной CSV файл
        sample_rate: Кратность выборки пикселей
        
    Returns:
        DataFrame со всеми точками из всех изображений
    """
    from pathlib import Path
    
    image_dir = Path(image_dir)
    extractor = ThermalLayerExtractor()
    
    all_points = []
    
    # Находим все термальные изображения
    thermal_files = list(image_dir.glob("DJI_*_T.JPG"))
    
    print(f"Найдено {len(thermal_files)} термальных изображений")
    
    for img_file in tqdm(thermal_files, desc="Обработка изображений"):
        try:
            # Извлекаем слой (с подвыборкой для экономии памяти)
            df = extractor.extract_sampled_layer(img_file, sample_rate=sample_rate)
            
            if len(df) > 0:
                df['filename'] = img_file.name
                df['filepath'] = str(img_file)
                all_points.append(df)
        except Exception as e:
            print(f"Ошибка обработки {img_file.name}: {e}")
    
    if not all_points:
        return pd.DataFrame()
    
    # Объединяем все точки
    result_df = pd.concat(all_points, ignore_index=True)
    
    # Сохраняем в CSV
    result_df.to_csv(output_csv, index=False, encoding='utf-8-sig')
    print(f"Данные сохранены в {output_csv}")
    print(f"Всего точек: {len(result_df)}")
    
    return result_df


if __name__ == "__main__":
    # Пример использования
    print("Тестирование извлечения термальных слоев...")
    
    extractor = ThermalLayerExtractor()
    
    # Тестовое изображение
    test_image = Path("УМПШ new термо/DJI_20251021103203_0001_T.JPG")
    
    if test_image.exists():
        print(f"Обработка: {test_image.name}")
        
        # Извлекаем слой с подвыборкой
        df = extractor.extract_sampled_layer(test_image, sample_rate=50)
        
        print(f"\nИзвлечено точек: {len(df)}")
        print("\nПример данных:")
        print(df.head(10))
        
        # Извлекаем горячие области
        hot_df = extractor.extract_hot_areas(test_image, threshold=None)
        print(f"\nГорячих точек (>90 перцентиль): {len(hot_df)}")
        
        if len(hot_df) > 0:
            print("\nГорячие точки:")
            print(hot_df[['pixel_x', 'pixel_y', 'latitude', 'longitude', 'temperature']].head(10))
    else:
        print(f"Файл не найден: {test_image}")

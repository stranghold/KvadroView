"""Группировка фото по GPS координатам с расчетом расстояний"""
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from sklearn.cluster import DBSCAN
from pyproj import Transformer, CRS
import math

from dji_thermal_parser import DJIThermalParser


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Вычисляет расстояние между двумя GPS точками в метрах (формула Гаверсинуса)
    
    Args:
        lat1, lon1: Координаты первой точки
        lat2, lon2: Координаты второй точки
    
    Returns:
        Расстояние в метрах
    """
    R = 6371000  # Радиус Земли в метрах
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * \
        math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c


class GPSClusterProcessor:
    """Группировка фото по GPS координатам с расчетом длины участков"""
    
    def __init__(self):
        self.parser = DJIThermalParser()
    
    def extract_gps_from_images(self, directory: Path) -> List[Dict]:
        """
        Извлекает GPS координаты всех термальных изображений в директории
        
        Args:
            directory: Путь к директории с фото
        
        Returns:
            Список словарей с метаданными: [{file, lat, lon, altitude, timestamp}, ...]
        """
        image_files = sorted(directory.glob("*_T.JPG"))
        
        gps_data = []
        
        for img_file in image_files:
            try:
                meta = self.parser.extract_metadata_with_temps(img_file)
                
                lat = meta.get('latitude')
                lon = meta.get('longitude')
                altitude = meta.get('altitude', 100)
                
                if lat and lon:
                    # Извлекаем номер из имени файла для сортировки
                    file_num = self._extract_file_number(img_file.name)
                    
                    gps_data.append({
                        'file': img_file.name,
                        'filepath': str(img_file),
                        'lat': lat,
                        'lon': lon,
                        'altitude': altitude,
                        'file_num': file_num,
                        'timestamp': meta.get('timestamp', '')
                    })
            except Exception as e:
                print(f"WARNING: Ошибка обработки {img_file.name}: {e}")
        
        # Сортируем по номеру файла
        gps_data.sort(key=lambda x: x['file_num'])
        
        return gps_data
    
    def _extract_file_number(self, filename: str) -> int:
        """Извлекает номер из имени файла DJI (например, 0007 из DJI_..._0007_T.JPG)"""
        try:
            parts = filename.split('_')
            for part in parts:
                if part.isdigit() and len(part) == 4:
                    return int(part)
        except:
            pass
        return 0
    
    def analyze_warehouse_length(self, gps_points: List[Dict]) -> Dict:
        """
        Анализирует протяженность склада по GPS координатам
        
        Args:
            gps_points: Список точек с GPS координатами
        
        Returns:
            Словарь с анализом: {total_length_m, num_photos, avg_distance_between_photos, trajectory}
        """
        if len(gps_points) < 2:
            return {
                'total_length_m': 0,
                'num_photos': len(gps_points),
                'avg_distance_between_photos': 0,
                'trajectory': []
            }
        
        # Первая и последняя точка
        first = gps_points[0]
        last = gps_points[-1]
        
        # Общая протяженность
        total_length = haversine_distance(
            first['lat'], first['lon'],
            last['lat'], last['lon']
        )
        
        # Расстояния между соседними фото
        distances = []
        trajectory = []
        
        for i in range(len(gps_points) - 1):
            dist = haversine_distance(
                gps_points[i]['lat'], gps_points[i]['lon'],
                gps_points[i+1]['lat'], gps_points[i+1]['lon']
            )
            distances.append(dist)
            
            trajectory.append({
                'from': gps_points[i]['file'],
                'to': gps_points[i+1]['file'],
                'distance_m': dist
            })
        
        avg_distance = np.mean(distances) if distances else 0
        
        return {
            'total_length_m': total_length,
            'num_photos': len(gps_points),
            'avg_distance_between_photos': avg_distance,
            'min_distance': min(distances) if distances else 0,
            'max_distance': max(distances) if distances else 0,
            'trajectory': trajectory,
            'start_point': (first['lat'], first['lon']),
            'end_point': (last['lat'], last['lon'])
        }
    
    def cluster_by_distance(self, image_metadata_list: List[Dict], 
                           max_distance_m: float = 3.0) -> Dict[str, Dict]:
        """
        Группирует фото по расстоянию используя DBSCAN
        
        Args:
            image_metadata_list: Список метаданных фото с GPS координатами
            max_distance_m: Максимальное расстояние между фото в группе (в метрах)
        
        Returns:
            Словарь групп: {scale1: {images: [...], length_m: float, center: (lat, lon), num_slices: int}, ...}
        """
        if len(image_metadata_list) == 0:
            return {}
        
        # Преобразуем GPS координаты в UTM для точного расчета расстояний
        first_point = image_metadata_list[0]
        utm_zone = self._get_utm_zone(first_point['lat'])
        transformer = Transformer.from_crs('EPSG:4326', f'EPSG:{utm_zone}', always_xy=True)
        
        # Конвертируем координаты в UTM
        utm_points = []
        for point in image_metadata_list:
            x, y = transformer.transform(point['lon'], point['lat'])
            utm_points.append([x, y])
        
        utm_array = np.array(utm_points)
        
        # Применяем DBSCAN кластеризацию
        # eps в метрах нужно преобразовать для UTM координат
        # UTM координаты уже в метрах, поэтому eps = max_distance_m
        clustering = DBSCAN(eps=max_distance_m, min_samples=1, metric='euclidean')
        labels = clustering.fit_predict(utm_array)
        
        # Группируем результаты
        groups = {}
        
        for idx, label in enumerate(labels):
            if label == -1:  # Шум (не должно быть при min_samples=1)
                label = max(labels) + 1 if len(labels) > 0 else 0
            
            scale_id = f'scale{label + 1}'
            
            if scale_id not in groups:
                groups[scale_id] = {
                    'images': [],
                    'utm_points': [],
                    'gps_points': []
                }
            
            groups[scale_id]['images'].append(image_metadata_list[idx])
            groups[scale_id]['utm_points'].append(utm_points[idx])
            groups[scale_id]['gps_points'].append((image_metadata_list[idx]['lat'], 
                                                   image_metadata_list[idx]['lon']))
        
        # Вычисляем длину участка и центр для каждой группы
        result_groups = {}
        
        for scale_id, group_data in groups.items():
            images = group_data['images']
            gps_points = group_data['gps_points']
            
            if len(images) == 0:
                continue
            
            # Длина участка группы (расстояние между крайними точками)
            if len(gps_points) > 1:
                segment_length = haversine_distance(
                    gps_points[0][0], gps_points[0][1],
                    gps_points[-1][0], gps_points[-1][1]
                )
            else:
                segment_length = 0
            
            # Центр группы (средняя координата)
            center_lat = np.mean([p[0] for p in gps_points])
            center_lon = np.mean([p[1] for p in gps_points])
            
            # Рекомендуемое количество срезов
            num_slices = self.recommend_slice_count(segment_length)
            
            result_groups[scale_id] = {
                'images': images,
                'length_m': segment_length,
                'center': (float(center_lat), float(center_lon)),
                'num_slices': num_slices,
                'photo_count': len(images)
            }
        
        return result_groups
    
    def _get_utm_zone(self, latitude: float) -> int:
        """Определяет UTM зону по широте"""
        # Для России обычно используется зона 44-54
        # Упрощенная версия: определяем зону по долготе
        # Для тестов используем стандартную зону
        if latitude >= 0:
            return 32654  # UTM Zone 54N (для Дальнего Востока России)
        else:
            return 32754  # UTM Zone 54S
    
    def calculate_segment_length(self, group_images: List[Dict]) -> float:
        """
        Вычисляет длину участка группы (расстояние между крайними фото)
        
        Args:
            group_images: Список изображений в группе
        
        Returns:
            Длина участка в метрах
        """
        if len(group_images) < 2:
            return 0.0
        
        first = group_images[0]
        last = group_images[-1]
        
        return haversine_distance(
            first['lat'], first['lon'],
            last['lat'], last['lon']
        )
    
    def recommend_slice_count(self, segment_length_m: float, min_slices: int = 4) -> int:
        """
        Рекомендует количество срезов на основе длины участка
        
        Args:
            segment_length_m: Длина участка в метрах
            min_slices: Минимальное количество срезов
        
        Returns:
            Количество срезов: max(min_slices, ceil(segment_length_m / 3))
        """
        return max(min_slices, math.ceil(segment_length_m / 3))


if __name__ == "__main__":
    # Setup UTF-8 encoding for main script
    from encoding_utils import setup_utf8_encoding
    setup_utf8_encoding()
    
    # Тест группировки
    processor = GPSClusterProcessor()
    
    test_dir = Path("DCIM/DJI_202511031507_003_LiveMissionRec")
    
    if test_dir.exists():
        print(f"Тестирование группировки GPS: {test_dir}")
        
        # Извлекаем GPS координаты
        gps_data = processor.extract_gps_from_images(test_dir)
        print(f"\nИзвлечено GPS координат: {len(gps_data)} фото")
        
        if len(gps_data) > 0:
            # Анализируем протяженность
            analysis = processor.analyze_warehouse_length(gps_data)
            print(f"\nАнализ протяженности склада:")
            print(f"  Общая длина: {analysis['total_length_m']:.1f} м")
            print(f"  Количество фото: {analysis['num_photos']}")
            print(f"  Среднее расстояние между фото: {analysis['avg_distance_between_photos']:.1f} м")
            print(f"  Минимальное расстояние: {analysis['min_distance']:.1f} м")
            print(f"  Максимальное расстояние: {analysis['max_distance']:.1f} м")
            
            # Группируем по расстоянию
            groups = processor.cluster_by_distance(gps_data, max_distance_m=3.0)
            
            print(f"\nГруппировка по ~3 метра:")
            print(f"  Создано групп: {len(groups)}")
            
            for scale_id, group_info in groups.items():
                print(f"\n{scale_id}:")
                print(f"  Фото в группе: {group_info['photo_count']}")
                print(f"  Длина участка: {group_info['length_m']:.1f} м")
                print(f"  Центр: ({group_info['center'][0]:.6f}, {group_info['center'][1]:.6f})")
                print(f"  Рекомендуемое количество срезов: {group_info['num_slices']}")
                print(f"  Фото: {[img['file'] for img in group_info['images'][:3]]}...")
    else:
        print(f"Тестовая директория не найдена: {test_dir}")


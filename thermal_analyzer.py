"""
DJI Mavic 3T Thermal Data Analyzer
Анализатор термальных данных с квадрокоптера DJI Mavic 3T
Интегрирован с точным парсером и базой данных
"""

import os
import json
import re
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Tuple, Optional
import exifread
from PIL import Image
import numpy as np
import pandas as pd
from tqdm import tqdm
from dji_thermal_parser import DJIThermalParser
from thermal_db import ThermalDatabase


class DJIThermalAnalyzer:
    """Класс для анализа термальных данных DJI Mavic 3T"""
    
    def __init__(self, image_dir: str, use_db: bool = False, db_config: Dict = None):
        self.image_dir = Path(image_dir)
        self.thermal_images = []
        self.visible_images = []
        self.temp_data = []
        self.parser = DJIThermalParser()
        self.db = None
        self.use_db = use_db
        
        # Подключаемся к БД если нужно
        if use_db and db_config:
            self.db = ThermalDatabase(**db_config)
            self.db.connect()
            self.db.create_tables()
        
        # Автоматически находим директорию с термальными изображениями
        if self.image_dir.exists():
            # Проверяем, есть ли файлы прямо в этой директории
            jpg_count = len(list(self.image_dir.glob("*.JPG")))
            if jpg_count == 0:
                # Ищем в поддиректориях
                for subdir in self.image_dir.iterdir():
                    if subdir.is_dir() and not subdir.name.startswith('.'):
                        jpg_files = list(subdir.glob("*.JPG"))
                        if len(jpg_files) > 100:  # Большая вероятность что это та директория
                            self.image_dir = subdir
                            print(f"Auto-found thermal directory: {subdir}")
                            break
        
    def scan_directory(self) -> None:
        """Сканирует директорию и находит все термальные и видимые изображения"""
        print(f"Skanirovanie direktorii: {self.image_dir}")
        
        # Проверяем, является ли путь директорией или файлом
        if self.image_dir.is_dir():
            files = sorted(list(self.image_dir.glob("*.JPG")))
        else:
            files = sorted(list(Path(self.image_dir).glob("*.JPG")))
        
        print(f"Found {len(files)} JPG files")
        
        for file in tqdm(files, desc="Обработка файлов"):
            if "_T.JPG" in file.name:
                # Найти соответствующий видимый файл
                visible_name = file.name.replace("_T.JPG", "_V.JPG")
                visible_path = self.image_dir / visible_name
                
                self.thermal_images.append({
                    'thermal': file,
                    'visible': visible_path if visible_path.exists() else None,
                    'timestamp': self._extract_timestamp(file.name)
                })
        
        print(f"NAYDENO {len(self.thermal_images)} termalnyh izobrazheniy")
        
    def _extract_timestamp(self, filename: str) -> Optional[datetime]:
        """Извлекает временную метку из имени файла DJI"""
        # Формат: DJI_20251021103203_0001_T.JPG
        pattern = r'DJI_(\d{8}_\d{6})_\d+_T\.JPG'
        match = re.match(pattern, filename)
        if match:
            try:
                timestamp_str = match.group(1)
                return datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
            except:
                pass
        return None
    
    def read_thermal_metadata(self, file_path: Path) -> Dict:
        """Читает метаданные термального изображения с использованием точного парсера"""
        # Используем точный парсер для извлечения температурных данных
        metadata = self.parser.extract_metadata_with_temps(file_path)
        
        # Добавляем горячие точки
        try:
            hot_spots = self.parser.get_hot_spots(file_path, top_n=10)
            metadata['hot_spots'] = hot_spots
        except Exception as e:
            print(f"WARNING: Hot spots не найдены: {e}")
            metadata['hot_spots'] = []
        
        return metadata
    
    def _parse_gps_coordinate(self, coord_tag, ref_tag) -> float:
        """Парсит GPS координату из EXIF"""
        values = coord_tag.values
        ref = ref_tag.values
        
        if isinstance(values, (list, tuple)) and len(values) >= 3:
            degrees = float(values[0])
            minutes = float(values[1])
            seconds = float(values[2])
            
            coord = degrees + minutes/60.0 + seconds/3600.0
            
            if ref == 'S' or ref == 'W':
                coord = -coord
                
            return coord
        return None
    
    def _estimate_temperature(self, pixel_value: float) -> float:
        """
        Оценивает температуру на основе значения пикселя
        DJI Mavic 3T диапазон обычно -40°C до 400°C
        Потребуется калибровка для точных измерений
        """
        # Базовая формула калибровки (требует уточнения)
        # Приблизительная калибровка для DJI Mavic 3T
        min_temp = -40
        max_temp = 400
        temp_range = max_temp - min_temp
        
        # Нормализуем значение пикселя (0-255) в диапазон температуры
        normalized = pixel_value / 255.0
        temperature = min_temp + (normalized * temp_range)
        
        return round(temperature, 2)
    
    def analyze_all_images(self) -> pd.DataFrame:
        """Анализирует все термальные изображения"""
        print("\nAnaliz termalnyh dannyh...")
        
        results = []
        
        for img_data in tqdm(self.thermal_images, desc="Чтение метаданных"):
            thermal_path = img_data['thermal']
            metadata = self.read_thermal_metadata(thermal_path)
            
            result = {
                'filename': thermal_path.name,
                'path': str(thermal_path),
                'timestamp': metadata.get('timestamp', ''),
                'latitude': metadata.get('latitude'),
                'longitude': metadata.get('longitude'),
                'min_temp': metadata.get('min_temp'),
                'max_temp': metadata.get('max_temp'),
                'mean_temp': metadata.get('mean_temp'),
                'median_temp': metadata.get('median_temp'),
                'std_temp': metadata.get('std_temp'),
                'hot_spots': metadata.get('hot_spots', []),
                'shape': metadata.get('shape')
            }
            
            results.append(result)
        
        df = pd.DataFrame(results)
        self.temp_data = df
        
        # Сохраняем в БД если подключена
        if self.use_db and self.db:
            saved_count = self.save_to_db(results)
            if saved_count > 0:
                print(f"[OK] Сохранено {saved_count} записей в БД")
        
        print(f"Analiz zavershen. Obrabotano {len(df)} izobrazheniy")
        
        return df
    
    def export_to_csv(self, output_path: str = "thermal_analysis.csv"):
        """Экспортирует данные в CSV"""
        if self.temp_data is None or len(self.temp_data) == 0:
            print("NET DANNYH DLYA EKSPORTA")
            return
        
        self.temp_data.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"Dannye eksportirovany v {output_path}")
    
    def get_statistics(self) -> Dict:
        """Возвращает статистику по температурным данным"""
        if self.temp_data is None or len(self.temp_data) == 0:
            return {}
        
        stats = {
            'total_images': len(self.temp_data),
            'images_with_gps': len(self.temp_data[self.temp_data['latitude'].notna()]),
            'min_temp': self.temp_data['mean_temp'].min() if self.temp_data['mean_temp'].notna().any() else None,
            'max_temp': self.temp_data['mean_temp'].max() if self.temp_data['mean_temp'].notna().any() else None,
            'avg_temp': self.temp_data['mean_temp'].mean() if self.temp_data['mean_temp'].notna().any() else None,
            'median_temp': self.temp_data['mean_temp'].median() if self.temp_data['mean_temp'].notna().any() else None,
            'std_temp': self.temp_data['mean_temp'].std() if self.temp_data['mean_temp'].notna().any() else None
        }
        
        return stats
    
    def save_to_db(self, results: List[Dict]) -> int:
        """Сохраняет результаты анализа в базу данных"""
        if not self.db:
            print("БД не подключена")
            return 0
        
        saved_count = self.db.bulk_insert_measurements(results)
        return saved_count
    
    def export_to_database(self, output_database: str = "thermal_db"):
        """Экспортирует данные в базу данных"""
        if not self.temp_data is None and len(self.temp_data) > 0:
            if self.db:
                results = self.temp_data.to_dict('records')
                self.save_to_db(results)
                print(f"✓ Данные экспортированы в БД")
            else:
                print("✗ БД не подключена")


def main():
    """Основная функция для запуска анализа"""
    import argparse
    
    parser = argparse.ArgumentParser(description='DJI Mavic 3T Thermal Analyzer')
    parser.add_argument('--dir', type=str, default='УМПШ new термо',
                       help='Директория с термальными изображениями')
    parser.add_argument('--output', type=str, default='thermal_analysis.csv',
                       help='Выходной CSV файл')
    
    args = parser.parse_args()
    
    # Создаем анализатор
    analyzer = DJIThermalAnalyzer(args.dir)
    
    # Сканируем директорию
    analyzer.scan_directory()
    
    # Анализируем изображения
    df = analyzer.analyze_all_images()
    
    # Выводим статистику
    stats = analyzer.get_statistics()
    print("\nStatistika analiza:")
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    
    # Экспортируем данные
    analyzer.export_to_csv(args.output)
    
    print(f"\nAnaliz zavershen! Rezultaty sohraneny v {args.output}")


if __name__ == "__main__":
    main()


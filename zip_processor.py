"""
Обработчик ZIP архивов с изображениями DJI Mavic 3T
Извлекает и обрабатывает термальные изображения из архивов
"""

import zipfile
import tempfile
import shutil
from pathlib import Path
from typing import List, Optional
from thermal_layer_extractor import ThermalLayerExtractor, process_multiple_images
import pandas as pd


class ZIPProcessor:
    """Класс для обработки ZIP архивов с термальными изображениями"""
    
    def __init__(self):
        self.extractor = ThermalLayerExtractor()
        self.temp_dir = None
    
    def extract_and_process(self, zip_path: str, sample_rate: int = 20) -> pd.DataFrame:
        """
        Извлекает ZIP архив и обрабатывает термальные изображения
        
        Args:
            zip_path: Путь к ZIP файлу
            sample_rate: Кратность выборки пикселей
            
        Returns:
            DataFrame с термальными данными
        """
        # Создаем временную директорию
        self.temp_dir = Path(tempfile.mkdtemp(prefix="thermal_extract_"))
        
        try:
            # Разархивируем
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(self.temp_dir)
            
            # Находим все термальные изображения
            thermal_files = list(self.temp_dir.rglob("DJI_*_T.JPG")) + list(self.temp_dir.rglob("*.JPG"))
            
            if not thermal_files:
                return pd.DataFrame()
            
            print(f"Найдено {len(thermal_files)} термальных изображений в архиве")
            
            # Обрабатываем каждое изображение
            all_points = []
            
            for img_file in thermal_files:
                try:
                    df = self.extractor.extract_sampled_layer(img_file, sample_rate=sample_rate)
                    
                    if len(df) > 0:
                        df['filename'] = img_file.name
                        df['filepath'] = str(img_file.relative_to(self.temp_dir))
                        
                        # Извлекаем временную метку из имени файла
                        df['timestamp'] = self._extract_timestamp_from_filename(img_file.name)
                        
                        all_points.append(df)
                except Exception as e:
                    print(f"Ошибка обработки {img_file.name}: {e}")
            
            if not all_points:
                return pd.DataFrame()
            
            # Объединяем все точки
            result_df = pd.concat(all_points, ignore_index=True)
            
            return result_df
            
        finally:
            # Не удаляем временную директорию сразу (может понадобиться для отладки)
            pass
    
    def cleanup(self):
        """Удаляет временную директорию"""
        if self.temp_dir and self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
            self.temp_dir = None
    
    def _extract_timestamp_from_filename(self, filename: str) -> Optional[str]:
        """Извлекает временную метку из имени файла DJI"""
        # Формат: DJI_20251021103203_0001_T.JPG
        try:
            parts = filename.replace('_T.JPG', '').split('_')
            if len(parts) >= 2:
                date_str = parts[1]  # 20251021103203
                if len(date_str) == 14:
                    # Преобразуем в читаемый формат
                    timestamp = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]} {date_str[8:10]}:{date_str[10:12]}:{date_str[12:14]}"
                    return timestamp
        except:
            pass
        return None
    
    def get_temporal_stats(self, df: pd.DataFrame) -> dict:
        """Возвращает временную статистику"""
        if 'timestamp' not in df.columns or len(df) == 0:
            return {}
        
        # Парсим временные метки
        df['datetime'] = pd.to_datetime(df['timestamp'], format='%Y-%m-%d %H:%M:%S', errors='coerce')
        
        # Убираем пустые значения
        df = df[df['datetime'].notna()]
        
        if len(df) == 0:
            return {}
        
        stats = {
            'total_points': len(df),
            'start_time': df['datetime'].min().isoformat(),
            'end_time': df['datetime'].max().isoformat(),
            'duration_minutes': (df['datetime'].max() - df['datetime'].min()).total_seconds() / 60,
            'unique_sessions': df['datetime'].dt.date.nunique(),
            'avg_temp_by_time': df.groupby(df['datetime'].dt.hour)['temperature'].mean().to_dict(),
            'max_temp_time': df.loc[df['temperature'].idxmax(), 'datetime'].isoformat() if len(df) > 0 else None,
            'min_temp_time': df.loc[df['temperature'].idxmin(), 'datetime'].isoformat() if len(df) > 0 else None
        }
        
        return stats


def process_uploaded_zip(zip_file_path: str, sample_rate: int = 20) -> pd.DataFrame:
    """Обрабатывает загруженный ZIP архив"""
    processor = ZIPProcessor()
    try:
        df = processor.extract_and_process(zip_file_path, sample_rate)
        return df
    finally:
        processor.cleanup()










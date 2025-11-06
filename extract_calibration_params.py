"""Улучшенный анализ EXIF для поиска калибровочных параметров DJI Thermal"""

import exifread
import struct
from pathlib import Path
import sys
import io
import numpy as np

# Настройка UTF-8 для Windows
if hasattr(sys.stdout, 'buffer') and not sys.stdout.closed:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if hasattr(sys.stderr, 'buffer') and not sys.stderr.closed:
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

def extract_all_exif_tags(file_path: Path):
    """Извлекает ВСЕ EXIF теги для поиска калибровочных параметров"""
    
    print("=" * 80)
    print(f"ПОЛНЫЙ АНАЛИЗ EXIF ДЛЯ ПОИСКА КАЛИБРОВОЧНЫХ ПАРАМЕТРОВ")
    print(f"Файл: {file_path.name}")
    print("=" * 80)
    
    with open(file_path, 'rb') as f:
        tags = exifread.process_file(f, details=True)
    
    print(f"\nВсего найдено EXIF тегов: {len(tags)}\n")
    
    # Группируем теги по категориям
    categories = {
        'DJI специфичные': [],
        'Температурные': [],
        'Калибровочные': [],
        'Геопозиция': [],
        'Изображение': [],
        'Камера': [],
        'Другие важные': []
    }
    
    # Ключевые слова для поиска
    dji_keywords = ['dji', 'maker', 'thermal', 'sensor']
    temp_keywords = ['temp', 'thermal', 'atemp', 'gain', 'offset', 'range', 'calibrat']
    geo_keywords = ['gps', 'latitude', 'longitude', 'altitude']
    image_keywords = ['image', 'width', 'height', 'resolution', 'exifimage']
    camera_keywords = ['focal', 'aperture', 'exposure', 'iso', 'fnumber']
    
    for tag_name in sorted(tags.keys()):
        tag_lower = tag_name.lower()
        tag_value = tags[tag_name]
        
        # Классификация
        if any(kw in tag_lower for kw in dji_keywords):
            categories['DJI специфичные'].append((tag_name, tag_value))
        elif any(kw in tag_lower for kw in temp_keywords):
            categories['Температурные'].append((tag_name, tag_value))
        elif any(kw in tag_lower for kw in geo_keywords):
            categories['Геопозиция'].append((tag_name, tag_value))
        elif any(kw in tag_lower for kw in image_keywords):
            categories['Изображение'].append((tag_name, tag_value))
        elif any(kw in tag_lower for kw in camera_keywords):
            categories['Камера'].append((tag_name, tag_value))
        elif tag_name in ['EXIF CameraTemperature', 'EXIF LensTemperature', 'EXIF AmbientTemperature',
                          'EXIF IRTemperature', 'EXIF TemperatureRange', 'EXIF Gain', 'EXIF Offset',
                          'EXIF Calibration']:
            categories['Калибровочные'].append((tag_name, tag_value))
        elif tag_name not in ['Image JPEGThumbnail', 'Image ThumbnailImage']:
            categories['Другие важные'].append((tag_name, tag_value))
    
    # Выводим результаты
    for category, items in categories.items():
        if items:
            print(f"\n{category.upper()} ({len(items)} тегов):")
            print("-" * 80)
            for tag_name, tag_value in items[:30]:  # Показываем первые 30
                print(f"  {tag_name}: {tag_value}")
            if len(items) > 30:
                print(f"  ... и еще {len(items) - 30} тегов")
    
    # Детальный анализ MakerNote
    print("\n" + "=" * 80)
    print("ДЕТАЛЬНЫЙ АНАЛИЗ MAKERNOTE")
    print("=" * 80)
    
    if 'EXIF MakerNote' in tags:
        maker_note = tags['EXIF MakerNote']
        print(f"\nТип: {type(maker_note)}")
        
        try:
            if hasattr(maker_note, 'values'):
                values = maker_note.values
                print(f"Размер: {len(values)} байт")
                
                # Конвертируем в байты
                bytes_data = bytes(values)
                
                # Ищем структуру данных
                print(f"\nАнализ структуры:")
                print(f"  Первые 100 байт (hex): {bytes_data[:100].hex()}")
                print(f"  Первые 100 байт (ascii): {bytes_data[:100]}")
                
                # Пробуем разные интерпретации
                if len(bytes_data) >= 4:
                    # Проверяем заголовок
                    header = bytes_data[:4]
                    print(f"\n  Заголовок (первые 4 байта): {header} ({header.hex()})")
                    
                    # Пробуем как структуру данных
                    if len(bytes_data) >= 20:
                        # Пробуем как float значения
                        try:
                            floats = struct.unpack('<5f', bytes_data[:20])
                            print(f"  Как float32 (первые 5): {floats}")
                        except:
                            pass
                        
                        # Пробуем как uint16
                        try:
                            uints = struct.unpack('<10H', bytes_data[:20])
                            print(f"  Как uint16 (первые 10): {uints}")
                            
                            # Масштабируем для возможных температур
                            scaled = [u / 100.0 for u in uints[:10]]
                            reasonable = [s for s in scaled if -100 < s < 200]
                            if reasonable:
                                print(f"  Как float (деленные на 100): {reasonable[:5]}")
                        except:
                            pass
                
                # Ищем возможные калибровочные параметры по всему MakerNote
                print(f"\n  Поиск калибровочных параметров:")
                for offset in range(0, min(len(bytes_data) - 16, 500), 10):
                    try:
                        chunk = bytes_data[offset:offset+16]
                        
                        # Пробуем как 4 float значения
                        floats = struct.unpack('<4f', chunk)
                        reasonable = [f for f in floats if -100 < f < 200 and not np.isnan(f) and not np.isinf(f)]
                        
                        if reasonable and len(reasonable) >= 2:
                            print(f"    Смещение {offset}: {reasonable}")
                            
                            # Проверяем могут ли это быть temp_min, temp_max, gain, offset
                            if len(reasonable) >= 2:
                                if -50 < reasonable[0] < 50 and 0 < reasonable[1] < 200:
                                    print(f"      ⭐ Возможные temp_min={reasonable[0]:.2f}, temp_max={reasonable[1]:.2f}")
                    except:
                        pass
        except Exception as e:
            print(f"Ошибка анализа MakerNote: {e}")
            import traceback
            traceback.print_exc()
    
    # Анализ всех числовых значений в EXIF
    print("\n" + "=" * 80)
    print("ПОИСК ЧИСЛОВЫХ ЗНАЧЕНИЙ В EXIF (возможные калибровочные параметры)")
    print("=" * 80)
    
    numeric_values = []
    for tag_name, tag_value in tags.items():
        try:
            if hasattr(tag_value, 'values'):
                values = tag_value.values
                if isinstance(values, (list, tuple)) and len(values) > 0:
                    # Пробуем интерпретировать как числа
                    try:
                        if isinstance(values[0], (int, float)):
                            numeric_values.append((tag_name, values))
                        elif isinstance(values[0], str) and '/' in str(values[0]):
                            # Дроби типа "91/10"
                            parts = str(values[0]).split('/')
                            if len(parts) == 2:
                                num = float(parts[0]) / float(parts[1])
                                numeric_values.append((tag_name, [num]))
                    except:
                        pass
        except:
            pass
    
    print(f"\nНайдено числовых значений: {len(numeric_values)}")
    for tag_name, values in numeric_values[:20]:
        print(f"  {tag_name}: {values}")

if __name__ == "__main__":
    file_path = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152414_0005_T.JPG")
    
    if not file_path.exists():
        print(f"Файл не найден: {file_path}")
        sys.exit(1)
    
    extract_all_exif_tags(file_path)



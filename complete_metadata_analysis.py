"""Полный анализ метаданных DJI Thermal для поиска параметров калибровки"""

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

def analyze_complete_metadata(file_path: Path):
    """Полный анализ всех метаданных для поиска параметров калибровки"""
    
    print("=" * 80)
    print(f"ПОЛНЫЙ АНАЛИЗ МЕТАДАННЫХ DJI THERMAL")
    print(f"Файл: {file_path.name}")
    print("=" * 80)
    
    # 1. Анализ EXIF
    print("\n1. АНАЛИЗ EXIF МЕТАДАННЫХ:")
    print("-" * 80)
    
    with open(file_path, 'rb') as f:
        tags = exifread.process_file(f, details=True)
    
    # Ищем все теги связанные с температурой и калибровкой
    thermal_tags = {}
    calibration_tags = {}
    camera_tags = {}
    
    for tag_name in sorted(tags.keys()):
        tag_lower = tag_name.lower()
        tag_value = tags[tag_name]
        
        # Температурные теги
        if any(kw in tag_lower for kw in ['temp', 'thermal', 'atemp', 'emiss', 'reflect', 'humid', 'distance']):
            thermal_tags[tag_name] = tag_value
        
        # Калибровочные теги
        if any(kw in tag_lower for kw in ['calibrat', 'gain', 'offset', 'coeff', 'param', 'range']):
            calibration_tags[tag_name] = tag_value
        
        # Камера/сенсор
        if any(kw in tag_lower for kw in ['model', 'serial', 'sensor', 'focal', 'fnumber', 'make']):
            camera_tags[tag_name] = tag_value
    
    print("\nТемпературные/калибровочные теги:")
    for tag_name, value in thermal_tags.items():
        print(f"  {tag_name}: {value}")
    
    print("\nКалибровочные параметры:")
    for tag_name, value in calibration_tags.items():
        print(f"  {tag_name}: {value}")
    
    print("\nИнформация о камере:")
    for tag_name, value in camera_tags.items():
        print(f"  {tag_name}: {value}")
    
    # 2. Анализ бинарной структуры файла
    print("\n\n2. АНАЛИЗ БИНАРНОЙ СТРУКТУРЫ:")
    print("-" * 80)
    
    with open(file_path, 'rb') as f:
        data = f.read()
    
    print(f"Размер файла: {len(data)} байт ({len(data)/1024:.1f} KB)")
    
    # Ищем все APP сегменты
    app_segments = {}
    pos = 0
    
    while pos < len(data) - 1:
        if data[pos] == 0xFF and pos + 1 < len(data):
            marker_type = data[pos + 1]
            
            if 0xE0 <= marker_type <= 0xEF:  # APP сегменты
                app_num = marker_type - 0xE0
                try:
                    length = struct.unpack('>H', data[pos+2:pos+4])[0]
                    segment_data = data[pos+4:pos+4+length-2]
                    
                    app_name = f"APP{app_num}"
                    if app_name not in app_segments:
                        app_segments[app_name] = []
                    
                    app_segments[app_name].append({
                        'position': pos,
                        'length': length,
                        'data': segment_data[:min(200, len(segment_data))],  # Первые 200 байт
                        'full_length': len(segment_data)
                    })
                    
                    pos += length + 2
                except:
                    pos += 1
            else:
                pos += 1
        else:
            pos += 1
    
    print("\nНайденные APP сегменты:")
    for app_name, segments in app_segments.items():
        print(f"\n  {app_name}: {len(segments)} сегмент(ов)")
        for i, seg in enumerate(segments[:3]):  # Показываем первые 3
            print(f"    Сегмент {i+1}:")
            print(f"      Позиция: {seg['position']}")
            print(f"      Длина: {seg['length']} байт")
            print(f"      Первые 32 байта (hex): {seg['data'][:32].hex()}")
            print(f"      Первые 32 байта (ascii): {seg['data'][:32]}")
            
            # Ищем паттерны
            if b'DJI' in seg['data'][:50]:
                print(f"      ✓ Найден паттерн 'DJI'")
            if b'iirp' in seg['data'][:50]:
                print(f"      ✓ Найден паттерн 'iirp'")
            
            # Проверяем размер radiometric данных
            if seg['full_length'] >= 512 * 640 * 2:
                print(f"      ✓ Размер достаточен для radiometric данных (640x512, 16-bit)")
    
    # 3. Извлекаем температурные данные и проверяем диапазон
    print("\n\n3. ПРОВЕРКА РЕАЛЬНОГО ДИАПАЗОНА ТЕМПЕРАТУР:")
    print("-" * 80)
    
    try:
        from dji_thermal_parser import DJIThermalParser
        
        parser = DJIThermalParser(gain_mode='high')
        temp_array = parser.extract_temperature_array(file_path, auto_calibrate=False)
        
        if temp_array is not None:
            print(f"Температурный массив извлечен:")
            print(f"  Размер: {temp_array.shape}")
            print(f"  Min (raw): {temp_array.min():.2f}°C")
            print(f"  Max (raw): {temp_array.max():.2f}°C")
            print(f"  Mean: {temp_array.mean():.2f}°C")
            print(f"  Median: {np.median(temp_array):.2f}°C")
            
            # Процентили для определения реального диапазона
            print(f"\n  Процентили:")
            for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
                print(f"    {p}%: {np.percentile(temp_array, p):.2f}°C")
            
            # Определяем реальный диапазон (как на скриншоте: -6.8°C до 24°C)
            p1 = np.percentile(temp_array, 1)
            p99 = np.percentile(temp_array, 99)
            
            print(f"\n  Реальный диапазон (1%-99% процентили):")
            print(f"    Min: {p1:.2f}°C")
            print(f"    Max: {p99:.2f}°C")
            print(f"    Диапазон из скриншота: -6.8°C до 24°C")
            
            if -10 <= p1 <= 0 and 15 <= p99 <= 30:
                print(f"    ✓ Диапазон соответствует скриншоту!")
            else:
                print(f"    ⚠ Диапазон отличается от скриншота")
                print(f"    Нужна дополнительная калибровка")
        else:
            print("✗ Не удалось извлечь температурный массив")
    except Exception as e:
        print(f"✗ Ошибка: {e}")
        import traceback
        traceback.print_exc()
    
    # 4. Анализ MakerNote для поиска параметров калибровки
    print("\n\n4. ДЕТАЛЬНЫЙ АНАЛИЗ MAKERNOTE:")
    print("-" * 80)
    
    if 'EXIF MakerNote' in tags:
        maker_note = tags['EXIF MakerNote']
        print(f"Тип: {type(maker_note)}")
        
        try:
            if hasattr(maker_note, 'values'):
                values = maker_note.values
                bytes_data = bytes(values)
                
                print(f"Размер: {len(bytes_data)} байт")
                print(f"Первые 100 байт (hex): {bytes_data[:100].hex()}")
                print(f"Первые 100 байт (ascii): {bytes_data[:100]}")
                
                # Ищем возможные float значения (emissivity, reflected temp и т.д.)
                print(f"\nПоиск float значений в MakerNote:")
                for offset in range(0, min(len(bytes_data) - 16, 500), 4):
                    try:
                        chunk = bytes_data[offset:offset+16]
                        
                        # Пробуем как 4 float значения
                        floats = struct.unpack('<4f', chunk)
                        reasonable = [f for f in floats if 0 <= f <= 100 and not np.isnan(f) and not np.isinf(f)]
                        
                        if reasonable:
                            print(f"  Смещение {offset}: {reasonable}")
                            
                            # Проверяем могут ли это быть параметры калибровки
                            if 0.8 <= reasonable[0] <= 1.0:  # emissivity
                                print(f"    ⭐ Возможный emissivity: {reasonable[0]:.3f}")
                            if 0 <= reasonable[0] <= 50:  # temperature
                                print(f"    ⭐ Возможная температура: {reasonable[0]:.2f}°C")
                            if 0 <= reasonable[0] <= 100:  # humidity
                                print(f"    ⭐ Возможная влажность: {reasonable[0]:.2f}%")
                    except:
                        pass
        except Exception as e:
            print(f"Ошибка анализа MakerNote: {e}")
    
    # 5. Выводим все теги для полного анализа
    print("\n\n5. ВСЕ EXIF ТЕГИ:")
    print("-" * 80)
    
    for tag_name in sorted(tags.keys()):
        if tag_name not in ['Image JPEGThumbnail', 'Image ThumbnailImage']:
            print(f"  {tag_name}: {tags[tag_name]}")

if __name__ == "__main__":
    # Ищем файл из скриншота
    test_file = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152422_0008_T.JPG")
    
    if not test_file.exists():
        # Ищем все файлы с похожим именем
        found_files = list(Path("DCIM").glob("**/*0008_T.JPG"))
        if found_files:
            test_file = found_files[0]
            print(f"Найден файл: {test_file}")
        else:
            # Используем любой доступный файл
            found_files = list(Path("DCIM").glob("**/*_T.JPG"))
            if found_files:
                test_file = found_files[0]
                print(f"Используем файл: {test_file}")
            else:
                print("Термальные файлы не найдены!")
                sys.exit(1)
    
    analyze_complete_metadata(test_file)


"""Анализ структуры термального файла DJI для поиска правильных параметров калибровки"""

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

def analyze_thermal_file(file_path: Path):
    """Полный анализ термального файла DJI"""
    
    print(f"=" * 80)
    print(f"АНАЛИЗ ФАЙЛА: {file_path.name}")
    print(f"=" * 80)
    
    if not file_path.exists():
        print(f"ERROR: Файл не найден: {file_path}")
        return
    
    # 1. Анализ EXIF метаданных
    print("\n1. EXIF МЕТАДАННЫЕ:")
    print("-" * 80)
    
    with open(file_path, 'rb') as f:
        tags = exifread.process_file(f, details=True)
        
        # Ищем все теги, связанные с температурой, калибровкой, настройками
        temp_related = []
        calibration_related = []
        dji_related = []
        all_important = []
        
        for tag in sorted(tags.keys()):
            tag_lower = tag.lower()
            
            if any(keyword in tag_lower for keyword in ['temp', 'thermal', 'atemp', 'calibrat', 'gain', 'range']):
                temp_related.append((tag, tags[tag]))
            
            if any(keyword in tag_lower for keyword in ['dji', 'app4', 'radiometric']):
                dji_related.append((tag, tags[tag]))
            
            if tag in ['EXIF CameraTemperature', 'EXIF LensTemperature', 'EXIF AmbientTemperature', 
                      'EXIF IRTemperature', 'EXIF ThermalData', 'EXIF TemperatureRange',
                      'EXIF Gain', 'EXIF Offset', 'EXIF Calibration']:
                calibration_related.append((tag, tags[tag]))
            
            # Важные теги для понимания изображения
            if tag in ['EXIF DateTimeOriginal', 'EXIF Make', 'EXIF Model', 'EXIF Software',
                      'EXIF ImageWidth', 'EXIF ImageLength', 'Image ImageWidth', 'Image ImageLength',
                      'EXIF FocalLength', 'EXIF FNumber', 'EXIF ExposureTime', 'EXIF ISOSpeedRatings']:
                all_important.append((tag, tags[tag]))
        
        print("\nТемпературные/калибровочные теги:")
        for tag, value in temp_related:
            print(f"  {tag}: {value}")
        
        print("\nDJI-специфичные теги:")
        for tag, value in dji_related:
            print(f"  {tag}: {value}")
        
        print("\nКалибровочные теги:")
        for tag, value in calibration_related:
            print(f"  {tag}: {value}")
        
        print("\nВажные EXIF теги:")
        for tag, value in all_important:
            print(f"  {tag}: {value}")
        
        # Анализируем EXIF MakerNote (DJI может хранить там калибровочные данные)
        print("\n\nАНАЛИЗ EXIF MakerNote:")
        print("-" * 80)
        if 'EXIF MakerNote' in tags:
            maker_note = tags['EXIF MakerNote']
            print(f"MakerNote тип: {type(maker_note)}")
            print(f"MakerNote значение: {maker_note}")
            
            # Пытаемся прочитать как байты
            try:
                if hasattr(maker_note, 'values'):
                    values = maker_note.values
                    if isinstance(values, (list, tuple)) and len(values) > 0:
                        print(f"MakerNote значения (первые 100): {values[:100]}")
                        
                        # Пробуем интерпретировать как строку
                        try:
                            bytes_data = bytes(values[:100])
                            print(f"MakerNote как строка: {bytes_data[:50]}")
                            if b'DJI' in bytes_data:
                                print("  ✓ Найден паттерн 'DJI' в MakerNote!")
                        except:
                            pass
            except Exception as e:
                print(f"Ошибка анализа MakerNote: {e}")
        
        print("\nВСЕ EXIF ТЕГИ (первые 50):")
        for i, (tag, value) in enumerate(sorted(tags.items())):
            if i >= 50:
                print(f"  ... и еще {len(tags) - 50} тегов")
                break
            print(f"  {tag}: {value}")
    
    # 2. Анализ бинарной структуры файла
    print("\n\n2. БИНАРНАЯ СТРУКТУРА:")
    print("-" * 80)
    
    with open(file_path, 'rb') as f:
        data = f.read()
        
        print(f"Размер файла: {len(data)} байт ({len(data)/1024:.1f} KB)")
        
        # Ищем APP4 сегмент (DJI radiometric data)
        print("\nПоиск APP4 сегментов (DJI radiometric data):")
        pos = 0
        app4_count = 0
        
        while pos < len(data) - 1:
            # Ищем маркер JPEG сегмента
            if data[pos] == 0xFF:
                marker_type = data[pos + 1]
                
                # APP4 маркер (0xE4)
                if marker_type == 0xE4:
                    app4_count += 1
                    length = struct.unpack('>H', data[pos+2:pos+4])[0]
                    
                    print(f"\n  APP4 сегмент #{app4_count} найден на позиции {pos}")
                    print(f"    Длина сегмента: {length} байт")
                    
                    # Получаем данные сегмента
                    segment_data = data[pos+4:pos+4+length-2]
                    
                    # Проверяем заголовок DJI
                    if pos + 4 < len(data) and data[pos+4:pos+8] == b'DJI ':
                        print(f"    ✓ Это DJI сегмент!")
                        print(f"    Размер данных: {len(segment_data)} байт")
                        print(f"    Первые 64 байта (hex): {segment_data[:64].hex()}")
                        
                        # Пытаемся понять структуру
                        if len(segment_data) >= 512 * 640 * 2 + 4:
                            print(f"    ✓ Достаточно данных для 640x512 изображения (16-bit)")
                            print(f"    Ожидаемый размер: {512 * 640 * 2} байт")
                            print(f"    Фактический размер: {len(segment_data)} байт")
                            
                            # Пытаемся извлечь первые несколько значений
                            if len(segment_data) >= 20:
                                # Пропускаем заголовок 'DJI '
                                thermal_data = segment_data[4:]
                                if len(thermal_data) >= 10:
                                    # Читаем первые 5 значений как uint16 (little-endian)
                                    values = struct.unpack('<5H', thermal_data[:10])
                                    print(f"    Первые 5 значений (uint16): {values}")
                                    
                                    # Пробуем как float
                                    if len(thermal_data) >= 20:
                                        try:
                                            values_f = struct.unpack('<5f', thermal_data[:20])
                                            print(f"    Первые 5 значений (float32): {values_f}")
                                        except:
                                            pass
                    else:
                        print(f"    ✗ Не DJI сегмент, первые 4 байта: {data[pos+4:pos+8]}")
                        
                        # Проверяем может быть это другой формат DJI данных
                        if pos + 4 < len(data):
                            header = data[pos+4:pos+min(pos+20, len(data))]
                            print(f"    Проверяем структуру сегмента:")
                            print(f"      Первые 16 байт (hex): {header[:16].hex()}")
                            print(f"      Первые 16 байт (ascii): {header[:16]}")
                            
                            # Пробуем найти паттерны калибровки
                            if b'DJI' in header[:10]:
                                print(f"      ✓ Найден паттерн 'DJI' в сегменте!")
                            
                            # Ищем возможные значения температур (float/double)
                            if len(segment_data) >= 20:
                                try:
                                    # Пробуем прочитать как float32 значения
                                    floats = struct.unpack('<5f', segment_data[:20])
                                    print(f"      Первые 5 значений как float32: {floats}")
                                    
                                    # Проверяем на разумные значения температур
                                    reasonable_temps = [f for f in floats if -50 < f < 150]
                                    if reasonable_temps:
                                        print(f"      ✓ Найдены разумные температурные значения: {reasonable_temps}")
                                except:
                                    pass
                        
                        print(f"    Размер данных: {len(segment_data)} байт")
                        print(f"    Первые 64 байта (hex): {segment_data[:64].hex()}")
                
                pos += 1
            else:
                pos += 1
        
        if app4_count == 0:
            print("  APP4 сегменты не найдены")
        
        # Ищем другие интересные сегменты
        print("\nПоиск других маркеров:")
        pos = 0
        markers = {}
        
        while pos < len(data) - 1:
            if data[pos] == 0xFF:
                marker_type = data[pos + 1]
                marker_name = {
                    0xD8: 'SOI (Start of Image)',
                    0xD9: 'EOI (End of Image)',
                    0xE0: 'APP0',
                    0xE1: 'APP1 (EXIF)',
                    0xE2: 'APP2',
                    0xE3: 'APP3',
                    0xE4: 'APP4 (DJI)',
                    0xE5: 'APP5',
                    0xE6: 'APP6',
                    0xE7: 'APP7',
                    0xE8: 'APP8',
                    0xE9: 'APP9',
                    0xEA: 'APP10',
                    0xEB: 'APP11',
                    0xEC: 'APP12',
                    0xED: 'APP13',
                    0xEE: 'APP14',
                    0xEF: 'APP15',
                    0xDA: 'SOS (Start of Scan)',
                }.get(marker_type, f'Unknown (0x{marker_type:02X})')
                
                if marker_name not in markers:
                    markers[marker_name] = []
                markers[marker_name].append(pos)
                
                # Пропускаем сегмент
                if 0xE0 <= marker_type <= 0xEF or marker_type == 0xDA:
                    try:
                        length = struct.unpack('>H', data[pos+2:pos+4])[0]
                        pos += length
                    except:
                        pos += 1
                else:
                    pos += 1
            else:
                pos += 1
        
        print("\nНайденные маркеры:")
        for marker_name, positions in markers.items():
            print(f"  {marker_name}: найдено {len(positions)} раз на позициях {positions[:5]}...")
    
    # 3. Пытаемся извлечь температурные данные текущим парсером
    print("\n\n3. ИЗВЛЕЧЕНИЕ ТЕМПЕРАТУРНЫХ ДАННЫХ:")
    print("-" * 80)
    
    try:
        from dji_thermal_parser import DJIThermalParser
        
        parser = DJIThermalParser()
        temp_array = parser.extract_temperature_array(file_path, auto_calibrate=False)
        
        if temp_array is not None:
            print(f"✓ Температурный массив успешно извлечен")
            print(f"  Размер: {temp_array.shape}")
            print(f"  Min: {temp_array.min():.2f}°C")
            print(f"  Max: {temp_array.max():.2f}°C")
            print(f"  Mean: {temp_array.mean():.2f}°C")
            print(f"  Median: {np.median(temp_array):.2f}°C")
            print(f"  Std: {temp_array.std():.2f}°C")
            
            # Процентили
            import numpy as np
            print(f"\n  Процентили:")
            for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
                print(f"    {p}%: {np.percentile(temp_array, p):.2f}°C")
        else:
            print("✗ Не удалось извлечь температурный массив")
    except Exception as e:
        print(f"✗ Ошибка при извлечении: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import sys
    
    # Проверяем аргументы командной строки
    if len(sys.argv) > 1:
        file_path = Path(sys.argv[1])
        if file_path.exists():
            analyze_thermal_file(file_path)
        else:
            print(f"Файл не найден: {file_path}")
    else:
        # Ищем файл
        file_pattern = "**/DJI_20251103152414_0005_T.JPG"
        found_files = list(Path('.').glob(file_pattern))
        
        if not found_files:
            # Пробуем другой паттерн
            file_pattern = "**/*DJI_20251103152414_0005_T*"
            found_files = list(Path('.').glob(file_pattern))
        
        if not found_files:
            print("Файл не найден, ищем все файлы с похожим именем...")
            found_files = list(Path('.').glob("**/*0005_T.JPG"))
        
        if found_files:
            print(f"Найдено файлов: {len(found_files)}")
            for f in found_files:
                print(f"  {f}")
            
            # Анализируем первый найденный JPG файл (не PDF)
            jpg_files = [f for f in found_files if f.suffix.lower() == '.jpg']
            if jpg_files:
                analyze_thermal_file(jpg_files[0])
            else:
                print("JPG файл не найден!")
        else:
            print("Файл не найден!")
            print("Укажите путь к файлу:")
            file_path = input().strip()
            if file_path:
                analyze_thermal_file(Path(file_path))

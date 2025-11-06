"""Углубленный анализ файла DJI для поиска калибровочных параметров температур"""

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

def analyze_all_app_segments(file_path: Path):
    """Анализирует все APP сегменты JPEG для поиска калибровочных данных"""
    
    print("\n" + "=" * 80)
    print("ДЕТАЛЬНЫЙ АНАЛИЗ ВСЕХ APP СЕГМЕНТОВ")
    print("=" * 80)
    
    with open(file_path, 'rb') as f:
        data = f.read()
    
    pos = 0
    app_segments = {}
    
    while pos < len(data) - 1:
        if data[pos] == 0xFF:
            marker_type = data[pos + 1]
            
            # APP сегменты (0xE0 - 0xEF)
            if 0xE0 <= marker_type <= 0xEF:
                app_num = marker_type - 0xE0
                try:
                    length = struct.unpack('>H', data[pos+2:pos+4])[0]
                    segment_data = data[pos+4:pos+4+length-2]
                    
                    app_name = f"APP{app_num}"
                    app_segments[app_name] = {
                        'position': pos,
                        'length': length,
                        'data': segment_data,
                        'header': segment_data[:min(64, len(segment_data))]
                    }
                    
                    pos += length
                except:
                    pos += 1
            else:
                pos += 1
        else:
            pos += 1
    
    # Анализируем каждый сегмент
    for app_name, seg_info in app_segments.items():
        print(f"\n{app_name} сегмент (позиция {seg_info['position']}, длина {seg_info['length']} байт):")
        print("-" * 80)
        
        header = seg_info['header']
        data_bytes = seg_info['data']
        
        # Проверяем заголовки
        print(f"  Первые 32 байта (hex): {header[:32].hex()}")
        print(f"  Первые 32 байта (ascii): {header[:32]}")
        
        # Ищем паттерны
        if b'DJI' in header[:20]:
            print(f"  ✓ Найден паттерн 'DJI'!")
        
        if b'iirp' in header[:20]:
            print(f"  ✓ Найден паттерн 'iirp' (возможно, IIRP формат)")
        
        # Проверяем размер данных (может быть radiometric)
        if len(data_bytes) >= 512 * 640 * 2:
            print(f"  ✓ Размер достаточен для radiometric данных (640x512, 16-bit)")
            print(f"    Ожидаемый: {512 * 640 * 2} байт")
            print(f"    Фактический: {len(data_bytes)} байт")
            
            # Пробуем прочитать как температурные данные
            try:
                thermal_data = data_bytes[:512*640*2]
                array = np.frombuffer(thermal_data, dtype='<u2')
                array = array.reshape((512, 640))
                
                # Пробуем разные калибровки
                print(f"\n    Тест разных калибровок:")
                for temp_min, temp_max in [(-20, 50), (-40, 150), (-50, 100), (0, 100)]:
                    normalized = array.astype(np.float32) / 255.0
                    temps = temp_min + normalized * (temp_max - temp_min)
                    print(f"      {temp_min}°C до {temp_max}°C: min={temps.min():.1f}, max={temps.max():.1f}, mean={temps.mean():.1f}")
            except Exception as e:
                print(f"    Ошибка при чтении как radiometric: {e}")
        
        # Ищем возможные калибровочные параметры (float значения)
        if len(data_bytes) >= 20:
            # Пробуем прочитать первые значения как float
            try:
                floats = struct.unpack('<10f', data_bytes[:40])
                reasonable = [f for f in floats if -100 < f < 200 and not np.isnan(f) and not np.isinf(f)]
                if reasonable:
                    print(f"  ✓ Найдены разумные float значения (первые 10): {floats[:10]}")
                    print(f"    Отфильтрованные разумные: {reasonable[:5]}")
            except:
                pass
            
            # Пробуем как double
            try:
                doubles = struct.unpack('<5d', data_bytes[:40])
                reasonable = [d for d in doubles if -100 < d < 200 and not np.isnan(d) and not np.isinf(d)]
                if reasonable:
                    print(f"  ✓ Найдены разумные double значения: {reasonable[:5]}")
            except:
                pass
        
        # Ищем текстовые строки с параметрами
        try:
            text = data_bytes[:min(200, len(data_bytes))].decode('ascii', errors='ignore')
            if any(keyword in text.lower() for keyword in ['temp', 'thermal', 'calibrat', 'gain', 'offset', 'range', 'min', 'max']):
                print(f"  ✓ Найдены текстовые паттерны:")
                lines = text.split('\x00')
                for line in lines[:10]:
                    if line.strip() and len(line.strip()) > 3:
                        print(f"      {line.strip()[:60]}")
        except:
            pass

def analyze_makernote(file_path: Path):
    """Детальный анализ EXIF MakerNote"""
    
    print("\n" + "=" * 80)
    print("ДЕТАЛЬНЫЙ АНАЛИЗ EXIF MAKERNOTE")
    print("=" * 80)
    
    with open(file_path, 'rb') as f:
        tags = exifread.process_file(f, details=True)
    
    if 'EXIF MakerNote' not in tags:
        print("  MakerNote не найден")
        return
    
    maker_note = tags['EXIF MakerNote']
    print(f"  Тип: {type(maker_note)}")
    
    try:
        if hasattr(maker_note, 'values'):
            values = maker_note.values
            
            print(f"  Размер: {len(values)} байт")
            print(f"  Первые 100 значений: {values[:100]}")
            
            # Конвертируем в байты
            bytes_data = bytes(values)
            print(f"\n  Как байты (первые 200):")
            print(f"    Hex: {bytes_data[:200].hex()}")
            print(f"    ASCII: {bytes_data[:200]}")
            
            # Пробуем найти структуру
            if b'DJI MakerNotes' in bytes_data:
                print(f"\n  ✓ Найден заголовок 'DJI MakerNotes'")
                offset = bytes_data.find(b'DJI MakerNotes')
                print(f"    Смещение: {offset}")
                
                # Читаем дальше
                remaining = bytes_data[offset+15:]
                print(f"    Данные после заголовка (первые 100 байт):")
                print(f"      Hex: {remaining[:100].hex()}")
                print(f"      ASCII: {remaining[:100]}")
                
                # Пробуем интерпретировать как структуру
                if len(remaining) >= 40:
                    # Может быть структура с калибровочными параметрами
                    try:
                        # Пробуем как float значения
                        floats = struct.unpack('<10f', remaining[:40])
                        print(f"\n    Как float32 (первые 10): {floats}")
                        
                        # Ищем разумные температурные значения
                        reasonable = [f for f in floats if -100 < f < 200 and not np.isnan(f) and not np.isinf(f)]
                        if reasonable:
                            print(f"    ✓ Разумные значения: {reasonable}")
                    except:
                        pass
                    
                    try:
                        # Пробуем как uint16
                        uints = struct.unpack('<20H', remaining[:40])
                        print(f"    Как uint16 (первые 20): {uints[:20]}")
                        
                        # Проверяем на возможные калибровочные коэффициенты
                        scaled = [u / 100.0 for u in uints[:20]]
                        reasonable = [s for s in scaled if -100 < s < 200]
                        if reasonable:
                            print(f"    Как float (деленные на 100): {reasonable[:10]}")
                    except:
                        pass
            
            # Ищем паттерны калибровки по всему MakerNote
            print(f"\n  Поиск паттернов калибровки во всем MakerNote:")
            
            # Пробуем разные интерпретации
            for offset in range(0, min(len(bytes_data) - 40, 500), 20):
                try:
                    chunk = bytes_data[offset:offset+40]
                    
                    # Пробуем как float
                    floats = struct.unpack('<10f', chunk)
                    reasonable = [f for f in floats if -50 < f < 150 and not np.isnan(f) and not np.isinf(f)]
                    
                    if reasonable and len(reasonable) >= 3:
                        print(f"    Смещение {offset}: найдены разумные значения: {reasonable[:5]}")
                        
                        # Проверяем могут ли это быть temp_min, temp_max, gain, offset
                        if len(reasonable) >= 4:
                            print(f"      Возможные параметры:")
                            print(f"        temp_min: {reasonable[0]:.2f}°C")
                            print(f"        temp_max: {reasonable[1]:.2f}°C")
                            print(f"        gain: {reasonable[2]:.4f}")
                            print(f"        offset: {reasonable[3]:.2f}°C")
                except:
                    pass
                    
    except Exception as e:
        print(f"  Ошибка анализа: {e}")
        import traceback
        traceback.print_exc()

def search_for_thermal_data_patterns(file_path: Path):
    """Ищет паттерны температурных данных в файле"""
    
    print("\n" + "=" * 80)
    print("ПОИСК ПАТТЕРНОВ ТЕМПЕРАТУРНЫХ ДАННЫХ")
    print("=" * 80)
    
    with open(file_path, 'rb') as f:
        data = f.read()
    
    # Ищем возможные места с radiometric данными
    # Ожидаемый размер: 512 * 640 * 2 = 655360 байт
    
    print("\nПоиск блоков данных размером ~655KB (640x512, 16-bit):")
    
    # Ищем большие блоки данных
    min_size = 600000  # Минимум 600KB
    max_size = 700000  # Максимум 700KB
    
    for i in range(0, len(data) - min_size, 10000):
        chunk = data[i:i+max_size]
        
        if len(chunk) >= min_size:
            # Проверяем может ли это быть radiometric данные
            try:
                # Пробуем прочитать как uint16 array
                array = np.frombuffer(chunk[:512*640*2], dtype='<u2')
                array = array.reshape((512, 640))
                
                # Проверяем распределение значений
                unique_count = len(np.unique(array))
                if unique_count > 100:  # Достаточно уникальных значений
                    print(f"\n  ✓ Найден потенциальный блок radiometric данных на позиции {i}")
                    print(f"    Уникальных значений: {unique_count}")
                    print(f"    Min raw: {array.min()}, Max raw: {array.max()}")
                    print(f"    Mean raw: {array.mean():.1f}")
                    
                    # Пробуем разные калибровки
                    print(f"    Тест калибровок:")
                    for temp_min, temp_max in [(-20, 50), (-40, 150), (-50, 100)]:
                        normalized = array.astype(np.float32) / 65535.0
                        temps = temp_min + normalized * (temp_max - temp_min)
                        print(f"      {temp_min}°C до {temp_max}°C: min={temps.min():.1f}, max={temps.max():.1f}, mean={temps.mean():.1f}")
                        
                        # Проверяем разумность
                        if -50 < temps.min() < 50 and -10 < temps.max() < 100:
                            print(f"        ⭐ ЭТИ ПАРАМЕТРЫ ВЫГЛЯДЯТ РАЗУМНО!")
                            
            except:
                pass

def main():
    import sys
    
    if len(sys.argv) > 1:
        file_path = Path(sys.argv[1])
    else:
        file_path = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152414_0005_T.JPG")
    
    if not file_path.exists():
        print(f"Файл не найден: {file_path}")
        return
    
    print("=" * 80)
    print(f"ПОЛНЫЙ АНАЛИЗ КАЛИБРОВОЧНЫХ ДАННЫХ")
    print(f"Файл: {file_path.name}")
    print("=" * 80)
    
    # 1. Анализ всех APP сегментов
    analyze_all_app_segments(file_path)
    
    # 2. Детальный анализ MakerNote
    analyze_makernote(file_path)
    
    # 3. Поиск паттернов в файле
    search_for_thermal_data_patterns(file_path)
    
    print("\n" + "=" * 80)
    print("АНАЛИЗ ЗАВЕРШЕН")
    print("=" * 80)

if __name__ == "__main__":
    main()


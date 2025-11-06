"""Анализ метаданных DJI Thermal для поиска параметров калибровки"""

import exifread
from pathlib import Path
import sys
import io

# Настройка UTF-8 для Windows
if hasattr(sys.stdout, 'buffer') and not sys.stdout.closed:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if hasattr(sys.stderr, 'buffer') and not sys.stderr.closed:
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

def analyze_thermal_metadata(file_path: Path):
    """Анализирует метаданные термального изображения для поиска параметров калибровки"""
    
    print("=" * 80)
    print(f"АНАЛИЗ МЕТАДАННЫХ ДЛЯ ПАРАМЕТРОВ КАЛИБРОВКИ")
    print(f"Файл: {file_path.name}")
    print("=" * 80)
    
    with open(file_path, 'rb') as f:
        tags = exifread.process_file(f, details=True)
    
    print("\nПОИСК ПАРАМЕТРОВ КАЛИБРОВКИ:")
    print("-" * 80)
    
    # Параметры из скриншота DTAT 3:
    # Emissivity: 0.95
    # Reflected Temp: 25.0 °C
    # Humidity: 50 %
    # Distance: 5 m
    
    calibration_params = {}
    
    # Ищем параметры во всех тегах
    for tag_name in sorted(tags.keys()):
        tag_lower = tag_name.lower()
        tag_value = tags[tag_name]
        
        # Ищем emissivity
        if 'emissivity' in tag_lower or 'emiss' in tag_lower:
            print(f"  ✓ Найден Emissivity: {tag_name} = {tag_value}")
            calibration_params['emissivity'] = tag_value
        
        # Ищем reflected temperature
        if 'reflect' in tag_lower and 'temp' in tag_lower:
            print(f"  ✓ Найден Reflected Temp: {tag_name} = {tag_value}")
            calibration_params['reflected_temp'] = tag_value
        
        # Ищем humidity
        if 'humidity' in tag_lower or 'humid' in tag_lower:
            print(f"  ✓ Найден Humidity: {tag_name} = {tag_value}")
            calibration_params['humidity'] = tag_value
        
        # Ищем distance
        if 'distance' in tag_lower or 'subjectdistance' in tag_lower:
            print(f"  ✓ Найден Distance: {tag_name} = {tag_value}")
            calibration_params['distance'] = tag_value
        
        # Ищем атмосферные параметры
        if 'atmospheric' in tag_lower or 'airtemp' in tag_lower:
            print(f"  ✓ Найден Atmospheric Param: {tag_name} = {tag_value}")
            calibration_params['atmospheric'] = tag_value
        
        # Ищем калибровочные коэффициенты
        if 'calibration' in tag_lower or 'gain' in tag_lower or 'offset' in tag_lower:
            print(f"  ✓ Найден Calibration Param: {tag_name} = {tag_value}")
            calibration_params['calibration'] = tag_value
    
    # Показываем все числовые значения, которые могут быть параметрами
    print("\nВСЕ ЧИСЛОВЫЕ ЗНАЧЕНИЯ (возможные параметры калибровки):")
    print("-" * 80)
    
    numeric_tags = []
    for tag_name, tag_value in tags.items():
        try:
            if hasattr(tag_value, 'values'):
                values = tag_value.values
                if isinstance(values, (list, tuple)) and len(values) > 0:
                    # Пробуем интерпретировать как числа
                    try:
                        if isinstance(values[0], (int, float)):
                            numeric_tags.append((tag_name, values))
                        elif isinstance(values[0], str) and '/' in str(values[0]):
                            # Дроби типа "91/10"
                            parts = str(values[0]).split('/')
                            if len(parts) == 2:
                                num = float(parts[0]) / float(parts[1])
                                if 0 < num < 100:  # Разумные значения для параметров
                                    numeric_tags.append((tag_name, [num]))
                    except:
                        pass
        except:
            pass
    
    for tag_name, values in numeric_tags[:30]:  # Показываем первые 30
        print(f"  {tag_name}: {values}")
    
    # Показываем все EXIF теги связанные с температурой и калибровкой
    print("\nВСЕ EXIF ТЕГИ (возможные параметры калибровки):")
    print("-" * 80)
    
    relevant_tags = []
    keywords = ['temp', 'thermal', 'atemp', 'calibrat', 'emiss', 'reflect', 'humid', 'distance', 
                'atmospheric', 'air', 'gain', 'offset', 'coeff', 'param']
    
    for tag_name in sorted(tags.keys()):
        tag_lower = tag_name.lower()
        if any(kw in tag_lower for kw in keywords):
            relevant_tags.append((tag_name, tags[tag_name]))
    
    for tag_name, tag_value in relevant_tags[:50]:
        print(f"  {tag_name}: {tag_value}")
    
    return calibration_params


if __name__ == "__main__":
    # Тестируем на файле из скриншота
    test_file = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152414_0005_T.JPG")
    
    if test_file.exists():
        params = analyze_thermal_metadata(test_file)
        
        print("\n" + "=" * 80)
        print("НАЙДЕННЫЕ ПАРАМЕТРЫ КАЛИБРОВКИ:")
        print("=" * 80)
        if params:
            for key, value in params.items():
                print(f"  {key}: {value}")
        else:
            print("  Параметры калибровки не найдены в стандартных EXIF тегах")
            print("  Возможно они находятся в MakerNote или других местах")
    else:
        print(f"Файл не найден: {test_file}")


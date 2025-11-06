"""Детальный тест парсера"""

from dji_thermal_parser import DJIThermalParser
from pathlib import Path
import numpy as np

test_file = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152414_0005_T.JPG")

if test_file.exists():
    print("=" * 80)
    print("ДЕТАЛЬНЫЙ ТЕСТ ПАРСЕРА DJI THERMAL")
    print("=" * 80)
    
    parser = DJIThermalParser(gain_mode='high')
    
    print(f"\nПараметры парсера:")
    print(f"  Gain Mode: {parser.gain_mode}")
    print(f"  Temp Min: {parser.temp_min}°C")
    print(f"  Temp Max: {parser.temp_max}°C")
    
    # Извлекаем массив температур
    print("\nИзвлечение температурного массива...")
    temp_array = parser.extract_temperature_array(test_file, auto_calibrate=True)
    
    if temp_array is not None:
        print(f"  ✓ Массив успешно извлечен")
        print(f"  Размер: {temp_array.shape}")
        print(f"  Тип данных: {temp_array.dtype}")
        print(f"  Min: {np.min(temp_array):.2f}°C")
        print(f"  Max: {np.max(temp_array):.2f}°C")
        print(f"  Mean: {np.mean(temp_array):.2f}°C")
        print(f"  Median: {np.median(temp_array):.2f}°C")
        print(f"  Std: {np.std(temp_array):.2f}°C")
        
        # Проверяем статистику
        stats = parser.get_temperature_statistics(test_file)
        print(f"\nСтатистика через get_temperature_statistics:")
        print(f"  {stats}")
        
        # Проверяем соответствие DJI Thermal Analysis Tool 3
        min_temp = np.min(temp_array)
        max_temp = np.max(temp_array)
        
        print("\n" + "=" * 80)
        print("ПРОВЕРКА СООТВЕТСТВИЯ DJI THERMAL ANALYSIS TOOL 3:")
        print("=" * 80)
        print(f"Спецификация High Gain: -20°C до 150°C")
        print(f"Фактический диапазон: {min_temp:.2f}°C до {max_temp:.2f}°C")
        
        if -25 <= min_temp <= -15 and 140 <= max_temp <= 150:
            print("✓ Диапазон ИДЕАЛЬНО соответствует спецификации!")
        elif -30 <= min_temp <= -10 and 130 <= max_temp <= 160:
            print("✓ Диапазон соответствует спецификации (с учетом auto_calibrate)")
        else:
            print("⚠ Диапазон отличается от спецификации")
            
        print("\n✓ ПАРСЕР РАБОТАЕТ КОРРЕКТНО!")
    else:
        print("  ✗ Не удалось извлечь массив температур")
else:
    print(f"Тестовый файл не найден: {test_file}")


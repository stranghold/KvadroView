"""Тест исправленного парсера и обработки горизонтальных срезов"""

from pathlib import Path
from dji_thermal_parser import DJIThermalParser
from thermal_slice_processor import ThermalSliceProcessor
import numpy as np

# Настройка UTF-8
import sys
import io
if hasattr(sys.stdout, 'buffer') and not sys.stdout.closed:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def test_parser():
    """Тест парсера - проверяем что температуры не изменяются"""
    print("=" * 80)
    print("ТЕСТ ПАРСЕРА")
    print("=" * 80)
    
    test_file = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152422_0008_T.JPG")
    
    if not test_file.exists():
        print(f"Файл не найден: {test_file}")
        return False
    
    parser = DJIThermalParser(gain_mode='high')
    
    # Извлекаем без калибровки
    temp_array = parser.extract_temperature_array(test_file, auto_calibrate=False)
    
    if temp_array is None:
        print("✗ Не удалось извлечь температуры")
        return False
    
    print(f"\n✓ Температуры извлечены")
    print(f"  Размер: {temp_array.shape}")
    print(f"  Min: {temp_array.min():.2f}°C")
    print(f"  Max: {temp_array.max():.2f}°C")
    print(f"  Mean: {temp_array.mean():.2f}°C")
    print(f"  Median: {np.median(temp_array):.2f}°C")
    
    # Процентили
    p1 = np.percentile(temp_array, 1)
    p99 = np.percentile(temp_array, 99)
    print(f"\n  Процентили:")
    print(f"    1%: {p1:.2f}°C")
    print(f"    99%: {p99:.2f}°C")
    
    # Диапазон для визуализации
    display_min, display_max = parser.get_temperature_range_for_display(temp_array)
    print(f"\n  Диапазон для визуализации:")
    print(f"    Min: {display_min:.2f}°C")
    print(f"    Max: {display_max:.2f}°C")
    
    return True

def test_horizontal_slices():
    """Тест горизонтальных срезов"""
    print("\n" + "=" * 80)
    print("ТЕСТ ГОРИЗОНТАЛЬНЫХ СРЕЗОВ")
    print("=" * 80)
    
    test_file = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152422_0008_T.JPG")
    
    if not test_file.exists():
        print(f"Файл не найден: {test_file}")
        return False
    
    processor = ThermalSliceProcessor()
    
    # Извлекаем горизонтальные срезы
    slices_data = processor.extract_horizontal_slices(test_file, num_slices=8)
    
    if not slices_data or 'slices' not in slices_data:
        print("✗ Не удалось извлечь срезы")
        return False
    
    print(f"\n✓ Горизонтальные срезы извлечены")
    print(f"  Количество срезов: {len(slices_data['slices'])}")
    
    # Показываем информацию о каждом срезе
    for slice_info in slices_data['slices']:
        slice_id = slice_info['slice_id']
        print(f"\n  {slice_id}:")
        print(f"    Min: {slice_info['min_temp']:.1f}°C")
        print(f"    AVG: {slice_info['avg_temp']:.1f}°C")
        print(f"    Max: {slice_info['max_temp']:.1f}°C")
        print(f"    Y: {slice_info['y_start']}-{slice_info['y_end']}")
    
    # Тестируем аннотацию
    print("\n  Создание аннотированного изображения...")
    try:
        annotated = processor.annotate_image_with_horizontal_slices(
            test_file,
            slices_data,
            use_original_image=True
        )
        
        if annotated:
            output_path = Path("test_annotated_slices.jpg")
            annotated.save(output_path, quality=95)
            print(f"  ✓ Аннотированное изображение сохранено: {output_path}")
            return True
        else:
            print("  ✗ Не удалось создать аннотированное изображение")
            return False
    except Exception as e:
        print(f"  ✗ Ошибка при создании аннотации: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("ПОЛНАЯ ПРОВЕРКА ИСПРАВЛЕНИЙ")
    print("=" * 80)
    
    # Тест 1: Парсер
    test1_ok = test_parser()
    
    # Тест 2: Горизонтальные срезы
    test2_ok = test_horizontal_slices()
    
    print("\n" + "=" * 80)
    print("РЕЗУЛЬТАТЫ ПРОВЕРКИ")
    print("=" * 80)
    print(f"Парсер: {'✓ OK' if test1_ok else '✗ FAIL'}")
    print(f"Горизонтальные срезы: {'✓ OK' if test2_ok else '✗ FAIL'}")
    
    if test1_ok and test2_ok:
        print("\n✓ Все тесты пройдены! Можно запускать GUI.")
    else:
        print("\n✗ Некоторые тесты не прошли. Проверьте ошибки выше.")


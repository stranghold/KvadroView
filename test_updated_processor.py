"""Обновленный процессор для использования улучшенной визуализации"""

from thermal_scale_processor import ThermalScaleProcessor
from enhanced_thermal_visualizer import EnhancedThermalVisualizer
from pathlib import Path
import numpy as np
from PIL import Image

# Тестируем обновленный процессор
test_dir = Path("DCIM/DJI_202511031507_003_LiveMissionRec")

if test_dir.exists():
    print("=" * 80)
    print("ТЕСТИРОВАНИЕ ОБНОВЛЕННОГО ПРОЦЕССОРА")
    print("=" * 80)
    
    processor = ThermalScaleProcessor()
    
    # Проверяем что визуализатор добавлен
    if hasattr(processor, 'visualizer'):
        print("\n✓ Визуализатор добавлен")
        info = processor.visualizer.get_calibration_info()
        print("Параметры калибровки:")
        for key, value in info.items():
            print(f"  {key}: {value}")
    
    # Тестируем визуализацию одного файла
    thermal_files = list(test_dir.glob("*_T.JPG"))
    if thermal_files:
        test_file = thermal_files[0]
        print(f"\nТестирование визуализации: {test_file.name}")
        
        # Создаем визуализацию с палитрой 'lava' (-10°C до +30°C)
        output_path = Path("test_output_thermal.jpg")
        thermal_img = processor.visualizer.visualize_thermal_image(
            test_file,
            palette_name='lava',
            output_path=output_path,
            add_scale=True
        )
        
        if thermal_img:
            print(f"✓ Визуализация создана: {output_path}")
            print(f"  Размер: {thermal_img.size}")
        else:
            print("✗ Ошибка создания визуализации")
else:
    print(f"Тестовая директория не найдена: {test_dir}")


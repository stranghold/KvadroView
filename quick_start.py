"""
Quick Start Guide для KvadroView
Быстрый старт для анализа термальных данных DJI Mavic 3T
"""

from pathlib import Path
from thermal_analyzer import DJIThermalAnalyzer
from thermal_visualizer import ThermalVisualizer
from dji_thermal_parser import DJIThermalParser

def quick_start_example():
    """Быстрый пример запуска анализа"""
    import sys
    import io
    
    # Исправляем кодировку для Windows
    if sys.platform == 'win32':
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    
    print("="*60)
    print("KvadroView - Быстрый старт анализа термальных данных")
    print("="*60)
    
    # 1. Анализ термальных изображений
    print("\n1. Анализ термальных изображений...")
    
    image_dir = "УМПШ new термо"
    
    # Проверяем наличие директории
    if not Path(image_dir).exists():
        print(f"✗ Директория {image_dir} не найдена!")
        print("Поместите термальные изображения в эту директорию")
        return
    
    # Создаем анализатор
    analyzer = DJIThermalAnalyzer(image_dir)
    
    # Сканируем директорию
    analyzer.scan_directory()
    
    if len(analyzer.thermal_images) == 0:
        print("✗ Термальные изображения не найдены!")
        return
    
    print(f"[OK] Найдено {len(analyzer.thermal_images)} термальных изображений")
    
    # Анализируем изображения
    df = analyzer.analyze_all_images()
    
    # Экспортируем в CSV
    analyzer.export_to_csv("thermal_analysis.csv")
    
    # Выводим статистику
    stats = analyzer.get_statistics()
    print("\n" + "="*60)
    print("Статистика анализа:")
    print("="*60)
    print(f"  Всего изображений: {stats.get('total_images', 0)}")
    print(f"  С GPS данными: {stats.get('images_with_gps', 0)}")
    avg_temp = stats.get('avg_temp', None)
    min_temp = stats.get('min_temp', None)
    max_temp = stats.get('max_temp', None)
    print(f"  Средняя температура: {avg_temp:.2f}C" if avg_temp else f"  Средняя температура: N/A")
    print(f"  Мин. температура: {min_temp:.2f}C" if min_temp else f"  Мин. температура: N/A")
    print(f"  Макс. температура: {max_temp:.2f}C" if max_temp else f"  Макс. температура: N/A")
    
    # 2. Создание визуализации
    print("\n" + "="*60)
    print("2. Создание интерактивной визуализации...")
    print("="*60)
    
    visualizer = ThermalVisualizer("thermal_analysis.csv")
    visualizer.load_data()
    
    # Создаем карту
    map_path = visualizer.create_interactive_map("thermal_map.html")
    print(f"[OK] Карта создана: {map_path}")
    
    # Создаем статистику
    visualizer.create_statistics_chart("thermal_stats.html")
    print(f"[OK] Статистика создана: thermal_stats.html")
    
    # 3. Демонстрация парсера
    print("\n" + "="*60)
    print("3. Демонстрация работы парсера...")
    print("="*60)
    
    # Берем первое изображение для примера
    if len(analyzer.thermal_images) > 0:
        first_image = analyzer.thermal_images[0]['thermal']
        parser = DJIThermalParser()
        
        # Статистика по изображению
        stats = parser.get_temperature_statistics(first_image)
        print(f"\nПример анализа: {first_image.name}")
        print(f"  Размер: {stats.get('shape', 'N/A')}")
        min_temp = stats.get('min_temp', None)
        max_temp = stats.get('max_temp', None)
        mean_temp = stats.get('mean_temp', None)
        print(f"  Мин. температура: {min_temp:.2f}C" if min_temp else f"  Мин. температура: N/A")
        print(f"  Макс. температура: {max_temp:.2f}C" if max_temp else f"  Макс. температура: N/A")
        print(f"  Средняя температура: {mean_temp:.2f}C" if mean_temp else f"  Средняя температура: N/A")
        
        # Горячие точки
        hot_spots = parser.get_hot_spots(first_image, top_n=5)
        print(f"\n  Топ-5 горячих точек:")
        for i, spot in enumerate(hot_spots, 1):
            print(f"    {i}. ({spot['x']}, {spot['y']}): {spot['temperature']:.2f}C")
    
    print("\n" + "="*60)
    print("[OK] Анализ завершен успешно!")
    print("="*60)
    print("\nРезультаты:")
    print("  - thermal_analysis.csv - данные анализа")
    print("  - thermal_map.html - интерактивная карта")
    print("  - thermal_stats.html - статистика и графики")
    print("\nОткройте thermal_map.html в браузере для просмотра карты")


if __name__ == "__main__":
    quick_start_example()

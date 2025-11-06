"""
KvadroView - DJI Mavic 3T Thermal Analysis System
Система анализа термальных данных квадрокоптера DJI Mavic 3T

Использование:
1. python main.py --analyze    # Анализ всех термальных изображений
2. python main.py --visualize  # Создание интерактивных карт
3. python main.py --all        # Полный анализ и визуализация
"""

import argparse
import os
from pathlib import Path
from thermal_analyzer import DJIThermalAnalyzer
from thermal_visualizer import ThermalVisualizer


def main():
    parser = argparse.ArgumentParser(
        description='KvadroView - Система анализа термальных данных DJI Mavic 3T'
    )
    
    parser.add_argument(
        '--analyze',
        action='store_true',
        help='Запустить анализ термальных изображений'
    )
    
    parser.add_argument(
        '--visualize',
        action='store_true',
        help='Создать интерактивные карты и визуализации'
    )
    
    parser.add_argument(
        '--all',
        action='store_true',
        help='Запустить полный анализ и визуализацию'
    )
    
    parser.add_argument(
        '--dir',
        type=str,
        default='.',
        help='Директория с термальными изображениями'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        default='thermal_analysis.csv',
        help='Выходной CSV файл'
    )
    
    parser.add_argument(
        '--open',
        action='store_true',
        help='Открыть карту в браузере после создания'
    )
    
    parser.add_argument(
        '--db',
        action='store_true',
        help='Сохранить данные в базу данных PostgreSQL'
    )
    
    parser.add_argument(
        '--db-host',
        type=str,
        default='localhost',
        help='Хост базы данных'
    )
    
    parser.add_argument(
        '--db-port',
        type=int,
        default=5432,
        help='Порт базы данных'
    )
    
    parser.add_argument(
        '--db-name',
        type=str,
        default='thermal_db',
        help='Имя базы данных'
    )
    
    parser.add_argument(
        '--db-user',
        type=str,
        default='postgres',
        help='Пользователь базы данных'
    )
    
    parser.add_argument(
        '--db-password',
        type=str,
        default='postgres',
        help='Пароль базы данных'
    )
    
    args = parser.parse_args()
    
    # Если не указаны флаги, показываем меню
    if not (args.analyze or args.visualize or args.all):
        show_menu()
        return
    
    # Полный анализ
    if args.all or (args.analyze and args.visualize):
        print("KvadroView - Полный анализ термальных данных DJI Mavic 3T\n")
        
        # Шаг 1: Анализ изображений
        print("="*60)
        print("SHAG 1: Analiz termalnyh izobrazheniy")
        print("="*60)
        
        # Конфигурация БД если нужно
        db_config = None
        if args.db:
            db_config = {
                'host': args.db_host,
                'port': args.db_port,
                'database': args.db_name,
                'user': args.db_user,
                'password': args.db_password
            }
            print(f"Подключение к БД: {args.db_host}:{args.db_port}/{args.db_name}")
        
        analyzer = DJIThermalAnalyzer(args.dir, use_db=args.db, db_config=db_config)
        analyzer.scan_directory()
        
        if len(analyzer.thermal_images) == 0:
            print("ERROR: Termalnye izobrazheniya ne naydeny!")
            return
        
        df = analyzer.analyze_all_images()
        
        # Выводим статистику
        stats = analyzer.get_statistics()
        print("\nStatistika analiza:")
        print(f"   Vsego izobrazheniy: {stats['total_images']}")
        print(f"   S GPS dannymi: {stats['images_with_gps']}")
        print(f"   Srednyaya temperatura: {stats['avg_temp']:.2f}C")
        print(f"   Minimalnaya temperatura: {stats['min_temp']:.2f}C")
        print(f"   Maksimalnaya temperatura: {stats['max_temp']:.2f}C")
        
        # Экспортируем данные
        analyzer.export_to_csv(args.output)
        
        # Шаг 2: Визуализация
        print("\n"+"="*60)
        print("SHAG 2: Sozdanie interaktivnoy vizualizacii")
        print("="*60)
        
        visualizer = ThermalVisualizer(args.output)
        visualizer.load_data()
        
        # Создаем карту
        map_path = visualizer.create_interactive_map("thermal_map.html")
        
        # Создаем статистику
        visualizer.create_statistics_chart("thermal_stats.html")
        
        # Открываем в браузере
        if args.open and map_path:
            visualizer.open_map_in_browser(map_path)
        
        print("\n"+"="*60)
        print("ANALIZ ZAVERSHEN!")
        print("="*60)
        print("\nSozdannye fayly:")
        print(f"  thermal_analysis.csv - Dannye analiza")
        print(f"  thermal_map.html - Interaktivnaya karta")
        print(f"  thermal_stats.html - Statistika i grafiky")
        print("\nDlya prosmotra karty otkroyte: thermal_map.html")
        
    elif args.analyze:
        # Только анализ
        print("Analiz termalnyh izobrazheniy\n")
        analyzer = DJIThermalAnalyzer(args.dir)
        analyzer.scan_directory()
        df = analyzer.analyze_all_images()
        analyzer.export_to_csv(args.output)
        
        stats = analyzer.get_statistics()
        print("\nStatistika:")
        for key, value in stats.items():
            print(f"   {key}: {value}")
        
    elif args.visualize:
        # Только визуализация
        print("Sozdanie vizualizacii\n")
        
        if not os.path.exists(args.output):
            print(f"ERROR: Fayl {args.output} ne nayden!")
            print("Snachala zapustite: python main.py --analyze")
            return
        
        visualizer = ThermalVisualizer(args.output)
        visualizer.load_data()
        visualizer.create_interactive_map("thermal_map.html")
        visualizer.create_statistics_chart("thermal_stats.html")
        
        if args.open:
            visualizer.open_map_in_browser("thermal_map.html")
        
        print("\nVizualizaciya zavershena!")


def show_menu():
    """Показывает меню выбора"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║    KvadroView - DJI Mavic 3T Thermal Analysis System        ║
╚══════════════════════════════════════════════════════════════╝

Выберите действие:

1. python main.py --analyze         - Анализ термальных изображений
2. python main.py --visualize       - Создание интерактивных карт
3. python main.py --all             - Полный анализ и визуализация
4. python main.py --all --open      - Полный анализ + открытие карты

Параметры:
   --dir УМПШ new термо             - Директория с изображениями
   --output thermal_analysis.csv    - Выходной CSV файл
   --open                            - Открыть карту в браузере

Примеры:
   python main.py --all --open
   python main.py --analyze --dir "УМПШ new термо"
   python main.py --visualize --output data.csv --open
""")


if __name__ == "__main__":
    main()


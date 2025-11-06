"""
Анализ термальных слоев с извлечением всех точек температуры по координатам
Главный скрипт для работы со слоями и экспортом в БД
"""

import argparse
from pathlib import Path
from thermal_layer_extractor import ThermalLayerExtractor, process_multiple_images
from db_exporter import ThermalDatabaseExporter
from tqdm import tqdm
import pandas as pd
import sys
import io


def setup_output_encoding():
    """Настройка кодировки для Windows"""
    if sys.platform == 'win32':
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def analyze_single_image(image_path: str, output_csv: str = None, 
                         sample_rate: int = 10, db_config: dict = None):
    """Анализ одного термального изображения"""
    setup_output_encoding()
    
    print("="*70)
    print("Анализ термального слоя - Одно изображение")
    print("="*70)
    
    image_path = Path(image_path)
    
    if not image_path.exists():
        print(f"[ERROR] Файл не найден: {image_path}")
        return
    
    extractor = ThermalLayerExtractor()
    
    print(f"\nОбработка: {image_path.name}")
    
    # Извлекаем слой
    print("Извлечение термального слоя...")
    df = extractor.extract_sampled_layer(image_path, sample_rate=sample_rate)
    
    if len(df) == 0:
        print("[ERROR] Не удалось извлечь данные")
        return
    
    print(f"[OK] Извлечено точек: {len(df)}")
    
    # Статистика
    print("\nСтатистика температуры:")
    print(f"  Минимум: {df['temperature'].min():.2f}C")
    print(f"  Максимум: {df['temperature'].max():.2f}C")
    print(f"  Средняя: {df['temperature'].mean():.2f}C")
    print(f"  Медиана: {df['temperature'].median():.2f}C")
    
    # Горячие точки
    threshold = df['temperature'].quantile(0.9)
    hot_points = df[df['temperature'] >= threshold]
    print(f"\nГорячих точек (>{threshold:.2f}C): {len(hot_points)}")
    
    # Сохранение
    if output_csv:
        df.to_csv(output_csv, index=False, encoding='utf-8-sig')
        print(f"\n[OK] Данные сохранены в: {output_csv}")
    
    # Экспорт в БД
    if db_config:
        print("\nЭкспорт в базу данных...")
        try:
            exporter = ThermalDatabaseExporter(**db_config)
            exporter.connect()
            exporter.create_tables_if_not_exists()
            
            # Добавляем метаданные
            df['filename'] = image_path.name
            df['filepath'] = str(image_path)
            
            count = exporter.export_layer_points(df)
            print(f"[OK] Экспортировано {count} точек в БД")
            
            exporter.close()
        except Exception as e:
            print(f"[ERROR] Ошибка экспорта в БД: {e}")
    
    # Показываем примеры точек
    print("\nПримеры координат и температур:")
    print(df[['pixel_x', 'pixel_y', 'latitude', 'longitude', 'temperature']].head(10).to_string())


def analyze_directory(image_dir: str, output_csv: str = "thermal_layers_all.csv",
                      sample_rate: int = 20, db_config: dict = None):
    """Анализ директории с термальными изображениями"""
    setup_output_encoding()
    
    print("="*70)
    print("Анализ термальных слоев - Директория изображений")
    print("="*70)
    
    # Обрабатываем все изображения
    df = process_multiple_images(image_dir, output_csv)
    
    if len(df) == 0:
        print("[ERROR] Не удалось извлечь данные")
        return
    
    print(f"\n[OK] Всего обработано точек: {len(df)}")
    
    # Общая статистика
    print("\nОбщая статистика:")
    print(f"  Уникальных изображений: {df['filename'].nunique()}")
    print(f"  Средняя температура: {df['temperature'].mean():.2f}C")
    print(f"  Минимальная: {df['temperature'].min():.2f}C")
    print(f"  Максимальная: {df['temperature'].max():.2f}C")
    
    # Горячие точки
    threshold = df['temperature'].quantile(0.9)
    hot_count = len(df[df['temperature'] >= threshold])
    print(f"\nГорячих точек (>{threshold:.2f}C): {hot_count}")
    
    # Экспорт в БД
    if db_config:
        print("\nЭкспорт в базу данных...")
        try:
            exporter = ThermalDatabaseExporter(**db_config)
            exporter.connect()
            exporter.create_tables_if_not_exists()
            
            count = exporter.export_layer_points(df, batch_size=1000)
            print(f"[OK] Экспортировано {count} точек в БД")
            
            exporter.close()
        except Exception as e:
            print(f"[ERROR] Ошибка экспорта в БД: {e}")


def export_csv_to_db(csv_path: str, db_config: dict):
    """Экспорт существующего CSV в БД"""
    setup_output_encoding()
    
    print("="*70)
    print("Экспорт CSV в базу данных")
    print("="*70)
    
    print(f"Загрузка: {csv_path}")
    df = pd.read_csv(csv_path)
    print(f"[OK] Загружено {len(df)} строк")
    
    # Экспорт в БД
    try:
        exporter = ThermalDatabaseExporter(**db_config)
        exporter.connect()
        exporter.create_tables_if_not_exists()
        
        count = exporter.export_layer_points(df, batch_size=1000)
        print(f"[OK] Экспортировано {count} точек в БД")
        
        exporter.close()
    except Exception as e:
        print(f"[ERROR] Ошибка экспорта: {e}")


def main():
    parser = argparse.ArgumentParser(
        description='Анализ термальных слоев DJI Mavic 3T'
    )
    
    parser.add_argument('--image', type=str, help='Путь к одному термальному изображению')
    parser.add_argument('--dir', type=str, default='УМПШ new термо', help='Директория с изображениями')
    parser.add_argument('--output', type=str, default='thermal_layers.csv', help='Выходной CSV файл')
    parser.add_argument('--sample', type=int, default=20, help='Кратность выборки пикселей')
    
    # Параметры БД
    parser.add_argument('--db', action='store_true', help='Экспортировать в БД')
    parser.add_argument('--db-host', type=str, default='localhost', help='Хост БД')
    parser.add_argument('--db-port', type=int, default=5432, help='Порт БД')
    parser.add_argument('--db-name', type=str, default='thermal_db', help='Имя БД')
    parser.add_argument('--db-user', type=str, default='postgres', help='Пользователь БД')
    parser.add_argument('--db-password', type=str, default='postgres', help='Пароль БД')
    
    # Экспорт существующего CSV
    parser.add_argument('--import-csv', type=str, help='Импортировать существующий CSV в БД')
    
    args = parser.parse_args()
    
    # Подготовка конфигурации БД
    db_config = None
    if args.db or args.import_csv:
        db_config = {
            'host': args.db_host,
            'port': args.db_port,
            'database': args.db_name,
            'user': args.db_user,
            'password': args.db_password
        }
    
    # Экспорт существующего CSV
    if args.import_csv:
        export_csv_to_db(args.import_csv, db_config)
        return
    
    # Анализ одного изображения
    if args.image:
        analyze_single_image(
            args.image, 
            output_csv=args.output,
            sample_rate=args.sample,
            db_config=db_config
        )
    else:
        # Анализ директории
        analyze_directory(
            args.dir,
            output_csv=args.output,
            sample_rate=args.sample,
            db_config=db_config
        )


if __name__ == "__main__":
    main()

"""
Детальная обработка термальных данных БЕЗ усреднения
Показывает ТОЧНЫЕ температуры в каждой точке БЕЗ blur/aggregation
"""

from pathlib import Path
import pandas as pd
import numpy as np
from thermal_layer_extractor import ThermalLayerExtractor
from tqdm import tqdm
import sys
import io

# Кодировка
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def process_directory_detailed(image_dir: str, sample_rate: int = 1):
    """
    Обрабатывает директорию БЕЗ усреднения, показывает ТОЧНЫЕ значения
    
    Args:
        image_dir: Путь к директории с изображениями
        sample_rate: С какой частотой брать пиксели (1 = все пиксели)
    """
    extractor = ThermalLayerExtractor()
    dir_path = Path(image_dir)
    
    # Находим все термальные изображения
    thermal_images = list(dir_path.glob("**/DJI_*_T.JPG"))
    
    if not thermal_images:
        print(f"Термальные изображения не найдены в {image_dir}")
        return
    
    print(f"Найдено {len(thermal_images)} термальных изображений")
    print("Обрабатываю БЕЗ усреднения - показываю ТОЧНЫЕ температуры...")
    
    all_points = []
    
    for img_path in tqdm(thermal_images, desc="Обработка изображений"):
        try:
            # Извлекаем EXACT temperature для каждой точки
            if sample_rate > 1:
                result = extractor.extract_sampled_layer(img_path, sample_rate=sample_rate)
            else:
                result = extractor.extract_layer_with_coordinates(img_path)
            
            if len(result) > 0:
                result['filename'] = img_path.name
                result['filepath'] = str(img_path)
                all_points.append(result)
                
        except Exception as e:
            print(f"Ошибка обработки {img_path.name}: {e}")
    
    if not all_points:
        print("Не удалось обработать изображения")
        return
    
    # Объединяем все точки
    df = pd.concat(all_points, ignore_index=True)
    
    print(f"\nВсего точек: {len(df)}")
    print(f"Уникальных изображений: {df['filename'].nunique()}")
    print(f"Температуры: {df['temperature'].min():.2f}C - {df['temperature'].max():.2f}C")
    
    # Сортируем по координатам для лучшей визуализации
    df = df.sort_values(['latitude', 'longitude', 'temperature'])
    
    # Сохраняем
    output_file = "thermal_layers_detailed.csv"
    df.to_csv(output_file, index=False)
    print(f"\n[OK] Данные сохранены в {output_file}")
    
    # Статистика по точкам с GPS
    gps_data = df[df['latitude'].notna() & df['longitude'].notna()]
    print(f"\nТочек с GPS координатами: {len(gps_data)}")
    
    if len(gps_data) > 0:
        print(f"\nКоординаты:")
        print(f"  Широта: {gps_data['latitude'].min():.6f} - {gps_data['latitude'].max():.6f}")
        print(f"  Долгота: {gps_data['longitude'].min():.6f} - {gps_data['longitude'].max():.6f}")
        print(f"  Центр: {gps_data['latitude'].mean():.6f}, {gps_data['longitude'].mean():.6f}")
    
    return df


def check_temperature_variance(csv_file="thermal_layers_detailed.csv"):
    """Проверяет вариацию температур для выявления аномалий (+5 рядом с +35)"""
    try:
        df = pd.read_csv(csv_file)
    except FileNotFoundError:
        print(f"\n[WARNING] Файл {csv_file} не найден")
        return
    
    print("\n=== Анализ резких изменений температуры ===")
    
    # Группируем по ближайшим координатам
    df['lat_rounded'] = (df['latitude'] * 10000).round() / 10000
    df['lon_rounded'] = (df['longitude'] * 10000).round() / 10000
    
    # Для каждой группы находим min/max
    grouped = df.groupby(['lat_rounded', 'lon_rounded'])
    
    anomalies = []
    for (lat, lon), group in grouped:
        temp_range = group['temperature'].max() - group['temperature'].min()
        
        if temp_range > 10:  # Разница больше 10C
            anomalies.append({
                'lat': lat,
                'lon': lon,
                'min_temp': group['temperature'].min(),
                'max_temp': group['temperature'].max(),
                'range': temp_range,
                'points': len(group)
            })
    
    if anomalies:
        print(f"\n[WARNING] Обнаружено {len(anomalies)} аномальных зон:")
        for anom in sorted(anomalies, key=lambda x: x['range'], reverse=True)[:10]:
            print(f"  {anom['range']:.1f}C перепад: {anom['min_temp']:.1f}C - {anom['max_temp']:.1f}C")
            print(f"    Координаты: {anom['lat']:.6f}, {anom['lon']:.6f}")
        
        anomalies_df = pd.DataFrame(anomalies)
        anomalies_df.to_csv('temperature_anomalies.csv', index=False)
        print("\n[OK] Сохранено в temperature_anomalies.csv")
    else:
        print("\n[OK] Резких скачков температуры не обнаружено")


if __name__ == "__main__":
    # Ищем директорию с данными
    dirs = ["New_old", "УМПШ new термо"]
    
    for dir_name in dirs:
        dir_path = Path(dir_name)
        if dir_path.exists():
            print(f"\nОбработка: {dir_path}")
            process_directory_detailed(str(dir_path), sample_rate=1)
            check_temperature_variance()
            break
    else:
        print("Директория не найдена. Укажите путь:")
        print([d.name for d in Path(".").iterdir() if d.is_dir()])

"""Анализ GPS координат всех термальных фото для определения протяженности склада"""
from pathlib import Path
from dji_thermal_parser import DJIThermalParser
import pandas as pd
import numpy as np

def haversine_distance(lat1, lon1, lat2, lon2):
    """Расчет расстояния между двумя GPS точками в метрах"""
    R = 6371000  # Радиус Земли в метрах
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = np.sin(dlat/2)**2 + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon/2)**2
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
    return R * c

parser = DJIThermalParser()
folder = Path('DCIM/DJI_202511031507_003_LiveMissionRec')
files = sorted(folder.glob('*_T.JPG'))

print(f'Найдено {len(files)} термальных фото')
print('='*70)

gps_data = []
for f in files:
    try:
        meta = parser.extract_metadata_with_temps(f)
        lat = meta.get('latitude')
        lon = meta.get('longitude')
        if lat and lon:
            gps_data.append({
                'file': f.name,
                'lat': lat,
                'lon': lon,
                'altitude': meta.get('altitude', 100)
            })
    except Exception as e:
        print(f'Ошибка обработки {f.name}: {e}')

df = pd.DataFrame(gps_data)
print(f'\nИзвлечено GPS координат: {len(df)} из {len(files)}')

if len(df) > 0:
    print('\nКоординаты всех фото:')
    print(df[['file', 'lat', 'lon']].to_string(index=False))
    
    print(f'\n{"="*70}')
    print('АНАЛИЗ ПРОТЯЖЕННОСТИ СКЛАДА:')
    print(f'{"="*70}')
    
    # Минимальные и максимальные координаты
    min_lat, max_lat = df['lat'].min(), df['lat'].max()
    min_lon, max_lon = df['lon'].min(), df['lon'].max()
    
    print(f'\nМинимальные координаты: lat={min_lat:.6f}, lon={min_lon:.6f}')
    print(f'Максимальные координаты: lat={max_lat:.6f}, lon={max_lon:.6f}')
    
    # Расчет расстояний
    lat_dist = haversine_distance(min_lat, min_lon, max_lat, min_lon)
    lon_dist = haversine_distance(min_lat, min_lon, min_lat, max_lon)
    total_dist = haversine_distance(min_lat, min_lon, max_lat, max_lon)
    
    print(f'\nРасстояние по широте: {lat_dist:.1f} м')
    print(f'Расстояние по долготе: {lon_dist:.1f} м')
    print(f'Общая протяженность: {total_dist:.1f} м')
    
    # Определение направления движения
    # Сортируем по времени (имя файла содержит timestamp)
    df_sorted = df.copy()
    df_sorted['file_num'] = df_sorted['file'].str.extract(r'(\d{4})_T\.JPG')[0].astype(int)
    df_sorted = df_sorted.sort_values('file_num')
    
    if len(df_sorted) > 1:
        print(f'\n{"="*70}')
        print('ТРАЕКТОРИЯ ПОЛЕТА:')
        print(f'{"="*70}')
        
        # Первая и последняя точка
        first = df_sorted.iloc[0]
        last = df_sorted.iloc[-1]
        
        print(f'Начало: {first["file"]} - ({first["lat"]:.6f}, {first["lon"]:.6f})')
        print(f'Конец: {last["file"]} - ({last["lat"]:.6f}, {last["lon"]:.6f})')
        
        # Расстояние от начала до конца
        flight_distance = haversine_distance(first['lat'], first['lon'], last['lat'], last['lon'])
        print(f'Протяженность полета: {flight_distance:.1f} м')
        
        # Расчет количества срезов
        # Если расстояние между фото ~3 метра, то на каждые 3 метра нужен один срез
        # Но каждый срез - это горизонтальная полоса на одном фото
        # Нужно понять: сколько фото покрывают весь склад и сколько срезов на каждом фото
        
        avg_distance_between_photos = flight_distance / (len(df_sorted) - 1) if len(df_sorted) > 1 else 0
        print(f'\nСреднее расстояние между фото: {avg_distance_between_photos:.1f} м')
        
        # Если склад идет дальше, нужно больше срезов
        # Количество срезов = количество фото в группе (если группируем по ~3м)
        # Но на каждом фото делаем 4 среза (L1-L4) по умолчанию
        # Если склад очень длинный, может быть больше групп фото
        
        print(f'\n{"="*70}')
        print('РЕКОМЕНДАЦИИ ПО КОЛИЧЕСТВУ СРЕЗОВ:')
        print(f'{"="*70}')
        
        # Если группируем по 3 метра
        num_groups_3m = int(total_dist / 3) + 1
        print(f'Если группировать по 3 метра: ~{num_groups_3m} групп')
        print(f'На каждую группу: 4 среза (L1-L4)')
        print(f'Всего срезов: ~{num_groups_3m * 4}')
        
        # Альтернатива: динамическое количество срезов в зависимости от длины
        # Если склад длинный, можно делать больше срезов на фото
        if total_dist > 50:
            print(f'\n⚠ Склад длинный ({total_dist:.1f} м)!')
            print(f'Рекомендуется динамическое количество срезов в зависимости от длины участка')
        
        # Сохраняем результаты
        output_file = folder / 'gps_analysis.csv'
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f'\n✓ Данные сохранены в: {output_file}')


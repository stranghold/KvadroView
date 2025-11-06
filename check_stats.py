import pandas as pd
import io
import sys

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

df = pd.read_csv('thermal_layers_detailed.csv')
print(f'Всего точек: {len(df):,}')
print(f'Уникальных изображений: {df["filename"].nunique()}')
print(f'\nТемпературы:')
print(f'  Мин: {df["temperature"].min():.2f}°C')
print(f'  Макс: {df["temperature"].max():.2f}°C')
print(f'  Средняя: {df["temperature"].mean():.2f}°C')
print(f'  Медиана: {df["temperature"].median():.2f}°C')

gps = df[df['latitude'].notna() & df['longitude'].notna()]
print(f'\nС GPS координатами: {len(gps):,} точек ({len(gps)/len(df)*100:.1f}%)')

if len(gps) > 0:
    print(f'\nПокрытие:')
    print(f'  Широта: {gps["latitude"].min():.6f} - {gps["latitude"].max():.6f}')
    print(f'  Долгота: {gps["longitude"].min():.6f} - {gps["longitude"].max():.6f}')
    print(f'  Центр: {gps["latitude"].mean():.6f}, {gps["longitude"].mean():.6f}')

# Проверяем аномальные скачки температур
print(f'\nПроверка резких перепадов температур...')
df['lat_round'] = (df['latitude'] * 10000).round() / 10000
df['lon_round'] = (df['longitude'] * 10000).round() / 10000
grouped = df.groupby(['lat_round', 'lon_round'])['temperature']
anomalies = grouped.agg(['min', 'max']).assign(range=lambda x: x['max'] - x['min'])
anomalies = anomalies[anomalies['range'] > 10]
if len(anomalies) > 0:
    print(f'Обнаружено {len(anomalies)} аномальных зон с перепадом >10°C')
    print(anomalies.sort_values('range', ascending=False).head())
else:
    print('Аномальных перепадов не обнаружено')










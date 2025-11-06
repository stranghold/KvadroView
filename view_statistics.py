import json
import numpy as np

with open('thermal_overlay_output/statistics.json', encoding='utf-8') as f:
    data = json.load(f)

print(f'Обработано изображений: {data["total_processed"]}')

temps = [img['temp_avg'] for img in data['images']]
print(f'\nСтатистика температур:')
print(f'  Мин: {min(temps):.1f}°C')
print(f'  Макс: {max(temps):.1f}°C')
print(f'  Средняя: {np.mean(temps):.1f}°C')
print(f'  Медиана: {np.median(temps):.1f}°C')
print(f'  Стд. откл: {np.std(temps):.1f}°C')

# Горячие точки (самые высокие температуры)
print(f'\nТоп-10 самых горячих изображений:')
sorted_imgs = sorted(data['images'], key=lambda x: x['temp_avg'], reverse=True)[:10]
for i, img in enumerate(sorted_imgs, 1):
    print(f"  {i}. {img['name']}: {img['temp_avg']:.1f}°C")


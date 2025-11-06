"""Анализ реальных значений пикселей в термальных изображениях"""

from PIL import Image
import numpy as np
from pathlib import Path

# Читаем термальное изображение
thermal_path = Path("UMPSH_new_oblet/DJI_20251021103206_0002_T.JPG")

if thermal_path.exists():
    img = Image.open(thermal_path)
    
    # Преобразуем в массив
    img_array = np.array(img.convert('L'))
    
    print(f"Анализ файла: {thermal_path.name}")
    print(f"Размер изображения: {img_array.shape}")
    print(f"\nСтатистика значений пикселей (0-255):")
    print(f"  Минимум: {img_array.min()}")
    print(f"  Максимум: {img_array.max()}")
    print(f"  Среднее: {img_array.mean():.2f}")
    print(f"  Медиана: {np.median(img_array):.2f}")
    print(f"  Стд.откл: {img_array.std():.2f}")
    
    # Гистограмма
    unique, counts = np.unique(img_array, return_counts=True)
    print(f"\nТоп-10 самых частых значений:")
    sorted_indices = np.argsort(counts)[::-1]
    for idx in sorted_indices[:10]:
        print(f"  Значение {unique[idx]}: встречается {counts[idx]} раз")
    
    # Проверим разные формулы конвертации
    print("\n\n=== Сравнение формул конвертации ===")
    
    # Формула 1: Текущая (неправильная)
    temp1 = -10 + (img_array / 255.0) * 160
    print(f"\nФормула 1: -10 + (pixel/255) * 160 (диапазон -10 до 150)")
    print(f"  Мин: {temp1.min():.1f}°C")
    print(f"  Макс: {temp1.max():.1f}°C")
    print(f"  Сред: {temp1.mean():.1f}°C")
    
    # Формула 2: Попробуем диапазон от 0 до 50°C
    temp2 = (img_array / 255.0) * 50
    print(f"\nФормула 2: (pixel/255) * 50 (диапазон 0 до 50)")
    print(f"  Мин: {temp2.min():.1f}°C")
    print(f"  Макс: {temp2.max():.1f}°C")
    print(f"  Сред: {temp2.mean():.1f}°C")
    
    # Формула 3: Попробуем диапазон от -10 до 50°C
    temp3 = -10 + (img_array / 255.0) * 60
    print(f"\nФормула 3: -10 + (pixel/255) * 60 (диапазон -10 до 50)")
    print(f"  Мин: {temp3.min():.1f}°C")
    print(f"  Макс: {temp3.max():.1f}°C")
    print(f"  Сред: {temp3.mean():.1f}°C")
    
    # Формула 4: Минимально возможный диапазон
    temp4 = 0 + (img_array / 255.0) * 40
    print(f"\nФормула 4: (pixel/255) * 40 (диапазон 0 до 40)")
    print(f"  Мин: {temp4.min():.1f}°C")
    print(f"  Макс: {temp4.max():.1f}°C")
    print(f"  Сред: {temp4.mean():.1f}°C")
    
    print("\n\nВопрос: Какая формула дает реалистичные температуры для октября?")
    print("Температура воздуха в октябре обычно 5-15°C, максимум 20-25°C")
    
else:
    print(f"Файл не найден: {thermal_path}")


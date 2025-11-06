#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Диагностика системы KvadroView"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pandas as pd
from pathlib import Path
import json

print("="*70)
print("🔍 ДИАГНОСТИКА СИСТЕМЫ KvadroView")
print("="*70)

# 1. Проверка CSV
csv_path = Path("thermal_layers.csv")
csv_status = "✅ Найден" if csv_path.exists() else "❌ НЕ НАЙДЕН"
print(f"\n1. thermal_layers.csv: {csv_status}")
if csv_path.exists():
    size_gb = csv_path.stat().st_size / (1024**3)
    print(f"   Размер: {size_gb:.2f} GB")
    try:
        df = pd.read_csv(csv_path, nrows=1)
        print(f"   Колонки: {list(df.columns)}")
        print(f"   ✅ CSV читается корректно")
    except Exception as e:
        print(f"   ❌ Ошибка чтения: {e}")

# 2. Проверка ортофотоплана
ortho_json = Path("orthomosaic_tiles_fixed.json")
ortho_status = "✅ Найден" if ortho_json.exists() else "❌ НЕ НАЙДЕН"
print(f"\n2. orthomosaic_tiles_fixed.json: {ortho_status}")
if ortho_json.exists():
    try:
        with open(ortho_json, 'r', encoding='utf-8') as f:
            tiles = json.load(f)
        print(f"   Файлов в индексе: {len(tiles)}")
        if tiles:
            largest = max(tiles, key=lambda x: x['width'] * x['height'])
            ortho_path = Path(largest['path'])
            print(f"   Главный файл: {ortho_path.name}")
            print(f"   Существует: {'✅ ДА' if ortho_path.exists() else '❌ НЕТ'}")
    except Exception as e:
        print(f"   ❌ Ошибка чтения: {e}")

# 3. Проверка сервера
import socket
print(f"\n3. Веб-сервер:")
try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('localhost', 8001))
    if result == 0:
        print(f"   ✅ Порт 8001 открыт")
    else:
        print(f"   ❌ Порт 8001 закрыт")
    sock.close()
except Exception as e:
    print(f"   ❌ Ошибка: {e}")

# 4. Проверка доступности страниц
print(f"\n4. Проверка страниц:")
try:
    import requests
    pages = [
        ('/', 'Главная'),
        ('/upload', 'Загрузка'),
        ('/map', 'HeatMap'),
        ('/bands', 'Полосы')
    ]
    
    for url, name in pages:
        try:
            response = requests.get(f'http://localhost:8001{url}', timeout=10)
            if response.status_code == 200:
                print(f"   ✅ {name:12} - {response.status_code} OK ({len(response.content)} байт)")
            else:
                print(f"   ⚠️  {name:12} - {response.status_code}")
        except requests.exceptions.Timeout:
            print(f"   ⏱️  {name:12} - Таймаут (> 10 сек)")
        except Exception as e:
            print(f"   ❌ {name:12} - Ошибка: {e}")
except ImportError:
    print("   ⚠️  requests не установлен, пропускаем HTTP проверку")

print("\n" + "="*70)
print("✅ ДИАГНОСТИКА ЗАВЕРШЕНА")
print("="*70)
print("\n📋 РЕКОМЕНДАЦИИ:")
print("  • Если страницы не грузятся - проверьте браузер")
print("  • Если долго грузится - подождите ~5-10 секунд")
print("  • Если ошибки - перезапустите сервер")
print("\n🌐 Ссылки:")
print("  http://localhost:8001/        - Главная")
print("  http://localhost:8001/map     - HeatMap")
print("  http://localhost:8001/bands   - Температурные полосы")











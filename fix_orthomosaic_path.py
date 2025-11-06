"""Исправление путей к ортофотоплану в JSON"""
import json
from pathlib import Path
import sys
import io

# Фикс кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Читаем JSON
try:
    with open('orthomosaic_tiles.json', 'r', encoding='utf-8') as f:
        tiles = json.load(f)
    
    print(f"Найдено {len(tiles)} записей")
    
    # Исправляем пути
    fixed_tiles = []
    for tile in tiles:
        old_path = tile['path']
        # Ищем файл по шаблону
        p = Path(old_path)
        
        # Проверяем существование
        if p.exists():
            tile['path'] = str(p)
            fixed_tiles.append(tile)
            print(f"[OK] Найден: {p}")
        else:
            # Пробуем найти в переименованной папке
            new_path = str(p).replace("УМПШ облет", "UMPSH_oblet")
            new_p = Path(new_path)
            if new_p.exists():
                tile['path'] = str(new_p)
                fixed_tiles.append(tile)
                print(f"[OK] Исправлен: {new_p}")
            else:
                print(f"[X] Не найден: {old_path}")
    
    # Сохраняем исправленный JSON
    with open('orthomosaic_tiles_fixed.json', 'w', encoding='utf-8') as f:
        json.dump(fixed_tiles, f, indent=2, ensure_ascii=False)
    
    print(f"\n[OK] Сохранено {len(fixed_tiles)} файлов в orthomosaic_tiles_fixed.json")
    
    # Показываем лучший ортофотоплан
    if fixed_tiles:
        best = max([t for t in fixed_tiles if 'p.tif' in t['path']], 
                   key=lambda x: x['width'] * x['height'])
        print(f"\n📸 Лучший ортофотоплан:")
        print(f"  Путь: {best['path']}")
        print(f"  Размер: {best['width']}x{best['height']}")
        print(f"  Координаты: {best['bounds']}")
        
except Exception as e:
    print(f"Ошибка: {e}")
    import traceback
    traceback.print_exc()

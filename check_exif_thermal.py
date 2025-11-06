"""Проверка EXIF данных в термальных изображениях для поиска температурных метаданных"""

import exifread
from pathlib import Path

thermal_path = Path("UMPSH_new_oblet/DJI_20251021103206_0002_T.JPG")

if thermal_path.exists():
    with open(thermal_path, 'rb') as f:
        tags = exifread.process_file(f, details=True)
        
        print(f"Анализ EXIF данных файла: {thermal_path.name}\n")
        
        # Ищем все метаданные, связанные с температурой
        print("Поиск метаданных, связанных с температурой:")
        found = False
        for tag in tags.keys():
            if 'temp' in tag.lower() or 'thermal' in tag.lower() or 'atemp' in tag.lower():
                print(f"  {tag}: {tags[tag]}")
                found = True
        
        if not found:
            print("  Не найдено метаданных с температурой")
        
        print("\n" + "="*50)
        print("ВСЕ EXIF метаданные:")
        print("="*50)
        
        for tag in sorted(tags.keys()):
            print(f"{tag}: {tags[tag]}")


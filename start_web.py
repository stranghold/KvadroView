"""
Скрипт запуска веб-интерфейса KvadroView
"""

import sys
import os
import webbrowser
import uvicorn
from pathlib import Path

def main():
    print("="*70)
    print("🚀 KvadroView - Web Interface")
    print("="*70)
    print()
    print("📂 Рабочая директория:", os.getcwd())
    print("📁 Директория с изображениями: УМПШ new термо")
    print()
    
    # Проверяем наличие директории
    image_dir = Path("УМПШ new термо")
    if image_dir.exists():
        jpg_files = list(image_dir.glob("*.JPG"))
        print(f"✅ Найдено изображений: {len(jpg_files)}")
    else:
        print("⚠️ Директория УМПШ new термо не найдена")
    
    print()
    print("="*70)
    print("🌐 Веб-интерфейс запускается...")
    print("="*70)
    print()
    print("📍 Откройте в браузере:")
    print("   http://localhost:8000")
    print()
    print("⚡ Нажмите Ctrl+C для остановки")
    print()
    
    # Открываем браузер
    try:
        webbrowser.open('http://localhost:8000')
        print("✅ Браузер открыт автоматически")
    except:
        print("⚠️ Не удалось открыть браузер автоматически")
        print("   Откройте вручную: http://localhost:8000")
    
    print()
    print("="*70)
    print()
    
    # Запускаем FastAPI
    uvicorn.run("web_app:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()










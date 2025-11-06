"""
Финальная рабочая версия KvadroView с правильным парсингом GPS
"""

from pathlib import Path
from simple_server import app, thermal_data

if __name__ == "__main__":
    import uvicorn
    
    print("="*70)
    print("KvadroView - Thermal Analysis Server")
    print("="*70)
    print("Open: http://localhost:8000")
    print("="*70)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)










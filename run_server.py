"""
Простой запуск веб-сервера KvadroView
"""

from pathlib import Path
import uvicorn
from modern_web_app import app

if __name__ == "__main__":
    print("="*60)
    print("KvadroView Web Server")
    print("="*60)
    print("Server starting on http://localhost:8000")
    print("Press Ctrl+C to stop")
    print("="*60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")










"""Простой веб-сервер для просмотра карты ортофотоплана"""
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import webbrowser
import sys
import os

from encoding_utils import setup_utf8_encoding
setup_utf8_encoding()


class CORSRequestHandler(SimpleHTTPRequestHandler):
    """HTTP сервер с поддержкой CORS"""
    
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        super().end_headers()
    
    def log_message(self, format, *args):
        # Убираем логирование каждого запроса
        pass


def start_server(port=8000, directory=None):
    """Запускает локальный веб-сервер"""
    if directory is None:
        directory = Path.cwd()
    else:
        directory = Path(directory)
    
    os.chdir(directory)
    
    server_address = ('', port)
    httpd = HTTPServer(server_address, CORSRequestHandler)
    
    url = f'http://localhost:{port}/interactive_map.html'
    print(f"Starting web server on http://localhost:{port}")
    print(f"Map URL: {url}")
    print("Press Ctrl+C to stop the server")
    
    # Открываем браузер
    webbrowser.open(url)
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
        httpd.shutdown()


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Start web server for orthomosaic map')
    parser.add_argument('--port', type=int, default=8000, help='Port number (default: 8000)')
    parser.add_argument('--dir', type=str, help='Directory with map files')
    
    args = parser.parse_args()
    
    if args.dir:
        map_dir = Path(args.dir)
    else:
        # Ищем папку с картой
        map_dir = Path("DCIM/DJI_202511031507_003_LiveMissionRec/processed/orthomosaic")
        if not map_dir.exists():
            print(f"ERROR: Map directory not found: {map_dir}")
            sys.exit(1)
    
    start_server(args.port, map_dir)


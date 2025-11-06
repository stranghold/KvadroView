"""
KvadroView Modern Web Interface
Современный веб-интерфейс с темной темой
"""

from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from pathlib import Path
import pandas as pd
import zipfile
import tempfile
import shutil
import os
import sys
import io

# Настройка кодировки
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from thermal_layer_extractor import ThermalLayerExtractor, process_multiple_images
from zip_processor import ZIPProcessor
import folium
from folium.plugins import HeatMap, MarkerCluster

app = FastAPI(title="KvadroView - Modern Thermal Analysis")

# Глобальные переменные
data = pd.DataFrame()
processing_status = {"status": "idle", "message": "", "progress": 0}


def get_template():
    """Возвращает HTML шаблон с темной темой"""
    return """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KvadroView - Thermal Analysis</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #1a1a2e;
            color: #ecf0f1;
            min-height: 100vh;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 30px;
            border-radius: 15px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }
        
        h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
            background: linear-gradient(45deg, #ffffff, #e0e0e0);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .subtitle {
            opacity: 0.9;
            font-size: 1.1em;
        }
        
        .menu {
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            margin-bottom: 30px;
        }
        
        .menu-btn {
            padding: 15px 30px;
            background: #2c3e50;
            color: white;
            text-decoration: none;
            border-radius: 10px;
            transition: all 0.3s;
            border: 2px solid transparent;
            font-weight: 600;
        }
        
        .menu-btn:hover {
            background: #34495e;
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(0,0,0,0.3);
            border-color: #3498db;
        }
        
        .content-box {
            background: #16213e;
            padding: 30px;
            border-radius: 15px;
            margin-bottom: 20px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.2);
        }
        
        .form-group {
            margin: 20px 0;
        }
        
        label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #3498db;
        }
        
        input[type="text"],
        input[type="file"],
        select {
            width: 100%;
            padding: 12px;
            background: #1a1a2e;
            border: 2px solid #34495e;
            border-radius: 8px;
            color: white;
            font-size: 14px;
        }
        
        input:focus, select:focus {
            outline: none;
            border-color: #3498db;
        }
        
        button {
            padding: 15px 35px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            cursor: pointer;
            font-size: 16px;
            font-weight: 600;
            transition: all 0.3s;
        }
        
        button:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 25px rgba(102, 126, 234, 0.4);
        }
        
        .status-bar {
            background: #2c3e50;
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
        }
        
        .status-text {
            font-size: 1.1em;
            margin-bottom: 10px;
        }
        
        .progress-bar {
            width: 100%;
            height: 30px;
            background: #1a1a2e;
            border-radius: 15px;
            overflow: hidden;
            position: relative;
        }
        
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #3498db, #2980b9);
            transition: width 0.3s ease;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: bold;
        }
        
        .info-box {
            background: #2c3e50;
            padding: 15px;
            border-radius: 10px;
            border-left: 4px solid #3498db;
            margin: 15px 0;
        }
        
        .stat-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }
        
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            border-radius: 10px;
            text-align: center;
        }
        
        .stat-value {
            font-size: 2em;
            font-weight: bold;
            margin: 10px 0;
        }
        
        .stat-label {
            opacity: 0.9;
            font-size: 0.9em;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>KvadroView</h1>
            <p class="subtitle">Thermal Analysis System - DJI Mavic 3T</p>
        </header>
        
        <div class="menu" id="menu">
            <a href="/" class="menu-btn">Home</a>
            <a href="/upload" class="menu-btn">Upload Data</a>
            <a href="/map" class="menu-btn">Map View</a>
            <a href="/stats" class="menu-btn">Statistics</a>
            <a href="/temporal" class="menu-btn">Time Analysis</a>
        </div>
        
        <div class="content-box" id="content">
            <p>Loading...</p>
        </div>
    </div>
    
    <script>
        // Простой роутер
        const routes = {
            '/': 'home',
            '/upload': 'upload',
            '/map': 'map',
            '/stats': 'stats',
            '/temporal': 'temporal'
        };
        
        function loadPage(page) {
            fetch(`/api/page/${page}`)
                .then(r => r.text())
                .then(html => {
                    document.getElementById('content').innerHTML = html;
                });
        }
        
        window.addEventListener('DOMContentLoaded', () => {
            const path = window.location.pathname || '/';
            const page = routes[path] || 'home';
            loadPage(page);
        });
        
        document.querySelectorAll('.menu-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                const path = new URL(e.target.href).pathname;
                window.history.pushState({}, '', path);
                const page = routes[path] || 'home';
                loadPage(page);
            });
        });
    </script>
</body>
</html>
    """


@app.get("/")
async def index():
    """Главная страница с современным интерфейсом"""
    return HTMLResponse(get_template())


@app.get("/upload")
async def upload_page():
    """Страница загрузки"""
    page = await get_page("upload")
    return page


@app.get("/map")
async def map_page():
    """Страница карты"""
    page = await get_page("map")
    return page


@app.get("/stats")
async def stats_page():
    """Страница статистики"""
    page = await get_page("stats")
    return page


@app.get("/api/page/{page}")
async def get_page(page: str):
    """Получение контента страницы"""
    if page == "home":
        return HTMLResponse("""
        <div class="stat-grid">
            <div class="stat-card">
                <div class="stat-value" id="total-points">-</div>
                <div class="stat-label">Total Points</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" id="avg-temp">-</div>
                <div class="stat-label">Average Temp</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" id="max-temp">-</div>
                <div class="stat-label">Max Temp</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" id="min-temp">-</div>
                <div class="stat-label">Min Temp</div>
            </div>
        </div>
        <div class="info-box">
            <h3>Welcome to KvadroView</h3>
            <p>Upload thermal data from DJI Mavic 3T to visualize temperatures on map.</p>
        </div>
        <script>
            fetch('/api/stats').then(r => r.json()).then(data => {
                document.getElementById('total-points').textContent = data.total_points || 0;
                document.getElementById('avg-temp').textContent = data.avg_temp ? data.avg_temp.toFixed(1) + 'C' : '-';
                document.getElementById('max-temp').textContent = data.max_temp ? data.max_temp.toFixed(1) + 'C' : '-';
                document.getElementById('min-temp').textContent = data.min_temp ? data.min_temp.toFixed(1) + 'C' : '-';
            });
        </script>
        """)
    
    elif page == "upload":
        # Получаем список директорий
        available_dirs = []
        for item in Path(".").iterdir():
            if item.is_dir() and not item.name.startswith(('.', '__')):
                jpg_count = len(list(item.glob("*.JPG")))
                if jpg_count > 0:
                    available_dirs.append((item.name, jpg_count))
        
        dirs_options = ''.join([f'<option value="{name}">{name} ({count} files)</option>' for name, count in available_dirs])
        
        # HTML с JavaScript - используем обычную строку, не f-string
        html_content = """
        <h2>Upload Thermal Data</h2>
        
        <div class="status-bar" id="upload-status" style="display:none;">
            <div class="status-text" id="status-text">Processing...</div>
            <div class="progress-bar">
                <div class="progress-fill" id="progress-fill" style="width:0%">0%</div>
            </div>
        </div>
        
        <div class="content-box">
            <h3>From Directory</h3>
            <form id="dir-form" onsubmit="return submitDirectory(event)">
                <div class="form-group">
                    <label>Select Directory:</label>
                    <select name="directory" required>
                        {dirs_options}
                    </select>
                </div>
                <div class="form-group">
                    <label>Sample Rate:</label>
                    <select name="sample_rate">
                        <option value="10">10 (balanced)</option>
                        <option value="20" selected>20 (recommended)</option>
                        <option value="50">50 (fast)</option>
                    </select>
                </div>
                <button type="submit">Process Directory</button>
            </form>
        </div>
        
        <div class="content-box">
            <h3>From ZIP Archive</h3>
            <form id="zip-form" onsubmit="return submitZIP(event)">
                <div class="form-group">
                    <label>Select ZIP File:</label>
                    <input type="file" name="file" accept=".zip" required>
                </div>
                <div class="form-group">
                    <label>Sample Rate:</label>
                    <select name="sample_rate">
                        <option value="10">10 (balanced)</option>
                        <option value="20" selected>20 (recommended)</option>
                        <option value="50">50 (fast)</option>
                    </select>
                </div>
                <button type="submit">Upload & Process ZIP</button>
            </form>
        </div>
        
        <script>
        async function submitDirectory(e) {
            e.preventDefault();
            document.getElementById('upload-status').style.display = 'block';
            updateStatus('Starting processing...', 10);
            
            const form = e.target;
            const formData = new FormData(form);
            
            try {
                const response = await fetch('/api/process-dir', {
                    method: 'POST',
                    body: formData
                });
                
                const result = await response.json();
                
                if (result.success) {
                    updateStatus('Success: ' + result.message, 100);
                    setTimeout(() => window.location.href = '/map', 2000);
                } else {
                    updateStatus('Error: ' + result.message, 0);
                }
            } catch (error) {
                updateStatus('Error: ' + error.message, 0);
            }
        }
        
        async function submitZIP(e) {
            e.preventDefault();
            document.getElementById('upload-status').style.display = 'block';
            updateStatus('Uploading ZIP...', 20);
            
            const form = e.target;
            const formData = new FormData(form);
            
            updateStatus('Extracting files...', 40);
            
            try {
                const response = await fetch('/api/process-zip', {
                    method: 'POST',
                    body: formData
                });
                
                updateStatus('Processing images...', 70);
                
                const result = await response.json();
                
                if (result.success) {
                    updateStatus('Success: ' + result.message, 100);
                    setTimeout(() => window.location.href = '/map', 2000);
                } else {
                    updateStatus('Error: ' + result.message, 0);
                }
            } catch (error) {
                updateStatus('Error: ' + error.message, 0);
            }
        }
        
        function updateStatus(text, progress) {
            document.getElementById('status-text').textContent = text;
            const fill = document.getElementById('progress-fill');
            fill.style.width = progress + '%';
            fill.textContent = progress + '%';
        }
        </script>
        """
        
        # Заменяем {dirs_options} в конце
        html_content = html_content.replace('{dirs_options}', dirs_options)
        return HTMLResponse(html_content)
    
    return HTMLResponse(f"<p>Page: {page}</p>")


@app.post("/api/process-dir")
async def process_directory(directory: str = Form(...), sample_rate: int = Form(20)):
    """Обработка директории"""
    global data
    
    try:
        data = process_multiple_images(directory, sample_rate=sample_rate)
        
        if len(data) > 0:
            return JSONResponse({
                "success": True,
                "message": f"Processed {len(data)} points",
                "points": len(data)
            })
        else:
            return JSONResponse({
                "success": False,
                "message": "No data extracted"
            }, status_code=400)
    except Exception as e:
        return JSONResponse({
            "success": False,
            "message": str(e)
        }, status_code=500)


@app.post("/api/process-zip")
async def process_zip(file: UploadFile = File(...), sample_rate: int = Form(10)):
    """Обработка ZIP архива"""
    global data
    
    try:
        temp_path = f"temp_{file.filename}"
        
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        processor = ZIPProcessor()
        try:
            data = processor.extract_and_process(temp_path, sample_rate=int(sample_rate))
            
            if len(data) > 0:
                return JSONResponse({
                    "success": True,
                    "message": f"Processed {len(data)} points from ZIP",
                    "points": len(data)
                })
            else:
                return JSONResponse({
                    "success": False,
                    "message": "No thermal images found in ZIP"
                }, status_code=400)
        finally:
            processor.cleanup()
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    except Exception as e:
        return JSONResponse({
            "success": False,
            "message": str(e)
        }, status_code=500)


@app.get("/api/stats")
async def get_stats():
    """Получение статистики"""
    global data
    
    if len(data) == 0:
        return JSONResponse({"total_points": 0})
    
    return JSONResponse({
        "total_points": len(data),
        "avg_temp": float(data['temperature'].mean()) if 'temperature' in data.columns else 0,
        "max_temp": float(data['temperature'].max()) if 'temperature' in data.columns else 0,
        "min_temp": float(data['temperature'].min()) if 'temperature' in data.columns else 0
    })


@app.get("/map")
async def map_view():
    """Просмотр карты"""
    global data
    
    if len(data) == 0:
        return HTMLResponse("""
        <div class="content-box">
            <h2>No Data</h2>
            <p>Please upload data first.</p>
            <a href="/upload" class="menu-btn">Upload Data</a>
        </div>
        """)
    
    # Создаем карту
    gps_data = data[data['latitude'].notna() & data['longitude'].notna()]
    
    if len(gps_data) == 0:
        return HTMLResponse("<div class='content-box'><h2>No GPS data</h2></div>")
    
    center_lat, center_lon = gps_data['latitude'].mean(), gps_data['longitude'].mean()
    
    m = folium.Map(location=[center_lat, center_lon], zoom_start=15, tiles='cartodb dark_matter')
    
    # Добавляем heatmap
    heat_data = [[row['latitude'], row['longitude'], row['temperature']] for _, row in gps_data.iterrows()]
    HeatMap(heat_data, radius=30, blur=15).add_to(m)
    
    m.save("thermal_map.html")
    return FileResponse("thermal_map.html", media_type='text/html')


@app.get("/stats")
async def stats_page():
    """Страница статистики"""
    global data
    
    if len(data) == 0:
        return HTMLResponse("<div class='content-box'><h2>No data</h2></div>")
    
    stats = {
        'total': len(data),
        'with_gps': len(data[data['latitude'].notna()]),
        'avg_temp': float(data['temperature'].mean()),
        'max_temp': float(data['temperature'].max()),
        'min_temp': float(data['temperature'].min())
    }
    
    return HTMLResponse(f"""
    <div class="stat-grid">
        <div class="stat-card">
            <div class="stat-value">{stats['total']}</div>
            <div class="stat-label">Total Points</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{stats['with_gps']}</div>
            <div class="stat-label">With GPS</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{stats['avg_temp']:.1f}C</div>
            <div class="stat-label">Average</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{stats['max_temp']:.1f}C</div>
            <div class="stat-label">Maximum</div>
        </div>
    </div>
    """)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

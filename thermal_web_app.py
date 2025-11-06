![1761543995065](image/thermal_web_app/1761543995065.png)![1761543997362](image/thermal_web_app/1761543997362.png)"""
Веб-интерфейс для KvadroView с ортофотопланом и детальной визуализацией
"""

from fastapi import FastAPI, Form, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from pathlib import Path
import pandas as pd
import os
import sys
import io
import json

# Кодировка
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from thermal_layer_extractor import process_multiple_images
from thermal_band_visualizer import ThermalBandVisualizer
import folium
from folium.plugins import HeatMap, MarkerCluster
import rasterio

app = FastAPI(title="KvadroView - Thermal Analysis")

# Глобальные данные
thermal_data = pd.DataFrame()
orthomosaic_path = None

# CSS стили
CSS = """<style>
*{margin:0;padding:0;box-sizing:border-box;}
body{font-family:Segoe UI,Tahoma,sans-serif;background:#1a1a2e;color:#ecf0f1;min-height:100vh;}
.container{max-width:1400px;margin:0 auto;padding:20px;}
header{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:30px;border-radius:15px;margin-bottom:20px;box-shadow:0 10px 30px rgba(0,0,0,0.3);}
h1{font-size:2em;margin-bottom:10px;}
.menu{display:flex;gap:15px;margin:20px 0;flex-wrap:wrap;}
.btn{padding:12px 25px;background:#2c3e50;color:white;text-decoration:none;border-radius:8px;transition:all 0.3s;display:inline-block;}
.btn:hover{background:#34495e;transform:translateY(-2px);box-shadow:0 5px 15px rgba(0,0,0,0.3);}
.btn.active{background:#e74c3c;}
.content-box{background:#16213e;padding:25px;border-radius:15px;margin-bottom:20px;box-shadow:0 5px 20px rgba(0,0,0,0.2);}
.form-group{margin:15px 0;}
label{display:block;margin-bottom:8px;font-weight:600;color:#3498db;}
input,select{width:100%;padding:12px;background:#1a1a2e;border:2px solid #34495e;border-radius:8px;color:white;font-size:14px;}
button{padding:12px 30px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;border:none;border-radius:8px;cursor:pointer;font-size:16px;}
button:hover{transform:translateY(-2px);box-shadow:0 10px 25px rgba(102,126,234,0.4);}
.progress{width:100%;height:30px;background:#1a1a2e;border-radius:15px;overflow:hidden;margin:15px 0;}
.progress-bar{height:100%;background:linear-gradient(90deg,#3498db,#2980b9);transition:width 0.3s;display:flex;align-items:center;justify-content:center;color:white;font-weight:bold;}
</style>"""

def get_header_menu(current="home"):
    """Меню навигации"""
    home_class = "btn active" if current=="home" else "btn"
    upload_class = "btn active" if current=="upload" else "btn"
    map_class = "btn active" if current=="map" else "btn"
    
    bands_class = "btn active" if current=="bands" else "btn"
    interactive_class = "btn active" if current=="interactive" else "btn"
    
    return f"""
    <div class="menu">
        <a href="/" class="{home_class}">🏠 Home</a>
        <a href="/upload" class="{upload_class}">📁 Загрузить данные</a>
        <a href="/map" class="{map_class}">🗺️ Карта (HeatMap)</a>
        <a href="/bands" class="{bands_class}">🌈 Карта (Полосы)</a>
        <a href="/interactive" class="{interactive_class}">🖱️ Интерактивная</a>
    </div>
    """

@app.get("/")
async def index():
    """Главная"""
    # Загрузим данные, если их нет
    global thermal_data
    if thermal_data.empty and Path('thermal_layers.csv').exists():
        try:
            thermal_data = pd.read_csv('thermal_layers.csv')
            print(f"✓ Загружено {len(thermal_data)} точек из thermal_layers.csv")
        except Exception as e:
            print(f"Ошибка загрузки данных: {e}")
    
    total = len(thermal_data)
    
    if total > 0 and 'temperature' in thermal_data.columns:
        avg_temp = thermal_data['temperature'].mean()
        min_temp = thermal_data['temperature'].min()
        max_temp = thermal_data['temperature'].max()
    else:
        avg_temp = 0
        min_temp = 0
        max_temp = 0
    
    html = f"""
<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>KvadroView</title>{CSS}</head>
<body>
<div class="container">
    <header>
        <h1>🌡️ KvadroView - Thermal Analysis</h1>
        <p>Анализ термальных данных DJI Mavic 3T с ортофотопланом</p>
    </header>
    {get_header_menu("home")}
    <div class="content-box">
        <h2>📊 Статистика</h2>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:20px;margin:20px 0;">
            <div style="background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:20px;border-radius:10px;text-align:center;">
                <div style="font-size:2.5em;font-weight:bold;">{total:,}</div>
                <div style="opacity:0.9;">Точек</div>
            </div>
            <div style="background:linear-gradient(135deg,#3498db 0%,#2980b9 100%);padding:20px;border-radius:10px;text-align:center;">
                <div style="font-size:2.5em;font-weight:bold;">{avg_temp:.1f}°C</div>
                <div style="opacity:0.9;">Средняя темп-ра</div>
            </div>
            <div style="background:linear-gradient(135deg,#e74c3c 0%,#c0392b 100%);padding:20px;border-radius:10px;text-align:center;">
                <div style="font-size:2em;font-weight:bold;">{max_temp:.1f}°C</div>
                <div style="opacity:0.9;">Максимум</div>
            </div>
            <div style="background:linear-gradient(135deg,#3498db 0%,#2980b9 100%);padding:20px;border-radius:10px;text-align:center;">
                <div style="font-size:2em;font-weight:bold;">{min_temp:.1f}°C</div>
                <div style="opacity:0.9;">Минимум</div>
            </div>
        </div>
    </div>
</div>
</body></html>
    """
    return HTMLResponse(html)


@app.get("/upload")
async def upload():
    """Страница загрузки"""
    # Список директорий с термальными данными
    dirs = [d.name for d in Path('.').iterdir() if d.is_dir() and not d.name.startswith('.')]
    
    html = f"""
<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Загрузка - KvadroView</title>{CSS}</head>
<body>
<div class="container">
    <header>
        <h1>📁 Загрузка термальных данных</h1>
        <p>Выберите директорию и степень детализации</p>
    </header>
    {get_header_menu("upload")}
    <div class="content-box">
        <h3 style="margin-bottom:20px;">Способ загрузки:</h3>
        
        <!-- Вариант 1: Выбор из списка -->
        <div style="margin-bottom:30px;padding:20px;background:#1a1a2e;border-radius:10px;">
            <h4>📁 Вариант 1: Выбор из текущей папки</h4>
            <form id="uploadFormList">
                <div class="form-group">
                    <label>📂 Директория:</label>
                    <select id="directory" name="directory">
                        <option value="">-- Выберите --</option>
                        {"".join([f'<option value="{d}">{d}</option>' for d in dirs])}
                    </select>
                </div>
                <div class="form-group">
                    <label>📊 Детализация (какой шаг пикселей):</label>
                    <select id="sampleRate" name="sample_rate">
                        <option value="1">Максимальная (все 640x512 пикселей)</option>
                        <option value="2">Высокая (каждый 2-й пиксель)</option>
                        <option value="5" selected>Средняя (каждый 5-й пиксель) ⭐</option>
                        <option value="10">Низкая (каждый 10-й пиксель, быстро)</option>
                        <option value="20">Минимальная (быстрая обработка)</option>
                    </select>
                    <small style="color:#7f8c8d;display:block;margin-top:5px;">
                        📌 Это шаг внутри каждого фото (640x512 пикселей)<br>
                        📌 Меньше шаг = больше точек = дольше обработка<br>
                        📌 5 = оптимально: быстро и достаточно детально
                    </small>
                </div>
                <button type="submit">🚀 Обработать</button>
            </form>
        </div>
        
        <!-- Вариант 2: Загрузка ZIP -->
        <div style="margin-bottom:30px;padding:20px;background:#1a1a2e;border-radius:10px;">
            <h4>📦 Вариант 2: Загрузка ZIP архива</h4>
            <form id="uploadZipForm">
                <div class="form-group">
                    <label>📦 Выберите ZIP файл с термальными снимками:</label>
                    <input type="file" accept=".zip" id="zipFile" name="zipfile" style="padding:10px;">
                </div>
                <div class="form-group">
                    <label>📊 Детализация:</label>
                    <select id="sampleRateZip">
                        <option value="5" selected>Средняя (каждый 5-й пиксель) ⭐</option>
                        <option value="1">Максимальная (все пиксели)</option>
                        <option value="2">Высокая (каждый 2-й)</option>
                        <option value="10">Низкая (быстро)</option>
                    </select>
                </div>
                <button type="submit">📤 Загрузить и обработать</button>
            </form>
        </div>
        
        <!-- Прогресс -->
        <div class="progress" style="display:none;" id="progress">
            <div class="progress-bar" id="progressBar" style="width:0%">
                <span id="progressText">0%</span>
            </div>
        </div>
    </div>
</div>

<script>
// Обработчик для варианта 1 (список директорий)
document.getElementById('uploadFormList').addEventListener('submit', async (e) => {{
    e.preventDefault();
    const progressDiv = document.getElementById('progress');
    const progressBar = document.getElementById('progressBar');
    const progressText = document.getElementById('progressText');
    
    const dir = document.getElementById('directory').value;
    const sampleRate = document.getElementById('sampleRate').value;
    
    if (!dir) {{
        alert('Выберите директорию!');
        return;
    }}
    
    progressDiv.style.display='block';
    progressBar.style.width='5%';
    progressText.textContent='Запуск обработки...';
    
    try {{
        // Запускаем обработку
        const response = await fetch(`/api/process?directory=${{dir}}&sample_rate=${{sampleRate}}`);
        const result = await response.json();
        
        if (result.success) {{
            // Начинаем опрос прогресса
            const progressInterval = setInterval(async () => {{
                const progressResp = await fetch('/api/progress');
                const progressData = await progressResp.json();
                
                progressBar.style.width = progressData.progress + '%';
                progressText.textContent = progressData.message;
                
                if (progressData.progress >= 100) {{
                    clearInterval(progressInterval);
                    setTimeout(() => window.location.href = '/map', 1500);
                }}
            }}, 500);  // Обновляем каждые 0.5 секунд
        }} else {{
            alert('Ошибка: ' + result.error);
            progressDiv.style.display='none';
        }}
    }} catch (error) {{
        alert('Ошибка: ' + error);
        progressDiv.style.display='none';
    }}
}});

// Обработчик для варианта 2 (ZIP)
document.getElementById('uploadZipForm').addEventListener('submit', async (e) => {{
    e.preventDefault();
    const progressDiv = document.getElementById('progress');
    const progressBar = document.getElementById('progressBar');
    const progressText = document.getElementById('progressText');
    const fileInput = document.getElementById('zipFile');
    const sampleRate = document.getElementById('sampleRateZip').value;
    
    if (!fileInput.files || fileInput.files.length === 0) {{
        alert('Выберите ZIP файл!');
        return;
    }}
    
    progressDiv.style.display='block';
    progressBar.style.width='10%';
    progressText.textContent='Загрузка файла...';
    
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    formData.append('sample_rate', sampleRate);
    
    try {{
        progressBar.style.width='30%';
        progressText.textContent='Отправка на сервер...';
        
        const response = await fetch('/api/upload-zip', {{
            method: 'POST',
            body: formData
        }});
        
        progressBar.style.width='60%';
        progressText.textContent='Обработка данных...';
        
        const result = await response.json();
        
        if (result.success) {{
            progressBar.style.width='100%';
            progressText.textContent='Готово! Точек: ' + result.points;
            setTimeout(() => window.location.href = '/map', 1500);
        }} else {{
            alert('Ошибка: ' + result.error);
            progressDiv.style.display='none';
        }}
    }} catch (error) {{
        alert('Ошибка: ' + error);
        progressDiv.style.display='none';
    }}
}});
</script>
</body></html>
    """
    return HTMLResponse(html)


import asyncio
import shutil

# Глобальная переменная для отслеживания прогресса
processing_status = {"progress": 0, "message": "Готов", "total": 0, "current": 0}

@app.get("/api/process")
async def process_data(directory: str = None, sample_rate: int = 5):
    """Обработка директории с термальными данными"""
    global thermal_data, processing_status
    
    try:
        if not directory:
            return JSONResponse({"success": False, "error": "Не указана директория"})
        
        dir_path = Path(directory)
        if not dir_path.exists():
            return JSONResponse({"success": False, "error": f"Директория {directory} не найдена"})
        
        # Запускаем обработку в фоне
        asyncio.create_task(process_in_background(str(dir_path), sample_rate))
        
        return JSONResponse({"success": True, "message": "Обработка запущена"})
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)})

async def process_in_background(dir_path: str, sample_rate: int):
    """Фоновая обработка с отслеживанием прогресса"""
    global thermal_data, processing_status
    
    try:
        processing_status = {"progress": 5, "message": "Сканирование директории...", "total": 0, "current": 0}
        
        # Обрабатываем
        thermal_data = process_multiple_images(
            dir_path, 
            output_csv="thermal_layers.csv",
            sample_rate=sample_rate
        )
        
        # Обновляем ортофотоплан
        processing_status = {"progress": 95, "message": "Поиск ортофотоплана...", "total": len(thermal_data), "current": len(thermal_data)}
        update_orthomosaic_index(dir_path)
        
        processing_status = {
            "progress": 100, 
            "message": f"Готово! {len(thermal_data):,} точек", 
            "total": len(thermal_data),
            "current": len(thermal_data)
        }
    except Exception as e:
        processing_status = {"progress": 0, "message": f"Ошибка: {str(e)}", "total": 0, "current": 0}

def update_orthomosaic_index(base_dir: str):
    """Обновление индекса ортофотопланов"""
    try:
        import rasterio
        from pathlib import Path
        
        # Ищем ортофотопланы
        base_path = Path(base_dir)
        ortho_patterns = [
            '**/orthomosaic/*.tif',
            '**/orthomosaic/*.tiff',
            '**/*orthomosaic*.tif',
            '**/*ortho*.tif'
        ]
        
        ortho_files = []
        for pattern in ortho_patterns:
            ortho_files.extend(base_path.glob(pattern))
        
        if not ortho_files:
            print("⚠️ Ортофотопланы не найдены")
            return
        
        tiles = []
        for ortho_file in ortho_files:
            try:
                with rasterio.open(ortho_file) as src:
                    bounds = src.bounds
                    tiles.append({
                        'path': str(ortho_file),
                        'bounds': {
                            'west': bounds.left,
                            'south': bounds.bottom,
                            'east': bounds.right,
                            'north': bounds.top
                        },
                        'width': src.width,
                        'height': src.height,
                        'crs': str(src.crs)
                    })
                    print(f"✓ Найден ортофотоплан: {ortho_file.name} ({src.width}x{src.height})")
            except Exception as e:
                print(f"✗ Ошибка чтения {ortho_file}: {e}")
        
        if tiles:
            with open('orthomosaic_tiles_fixed.json', 'w', encoding='utf-8') as f:
                json.dump(tiles, f, indent=2, ensure_ascii=False)
            print(f"✓ Сохранено {len(tiles)} ортофотопланов в orthomosaic_tiles_fixed.json")
    except Exception as e:
        print(f"⚠️ Ошибка обновления ортофотопланов: {e}")

@app.get("/api/progress")
async def get_progress():
    """Получение текущего прогресса обработки"""
    return JSONResponse(processing_status)


@app.post("/api/upload-zip")
async def upload_zip(file: UploadFile = File(...), sample_rate: int = Form(5)):
    """Загрузка ZIP архива"""
    global thermal_data
    
    import tempfile
    import os
    
    try:
        # Сохраняем временный файл
        temp_path = f"temp_{file.filename}"
        
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Обрабатываем ZIP
        from zip_processor import ZIPProcessor
        processor = ZIPProcessor()
        
        try:
            thermal_data = processor.extract_and_process(temp_path, sample_rate=int(sample_rate))
            
            if len(thermal_data) > 0:
                return JSONResponse({
                    "success": True,
                    "points": len(thermal_data),
                    "avg_temp": float(thermal_data['temperature'].mean())
                })
            else:
                return JSONResponse({
                    "success": False,
                    "error": "Не найдено термальных изображений в ZIP"
                }, status_code=400)
                
        finally:
            processor.cleanup()
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    except Exception as e:
        import traceback
        return JSONResponse({
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }, status_code=500)


@app.get("/map")
async def map_page():
    """Интерактивная карта с ортофотопланом"""
    global thermal_data, orthomosaic_path
    
    # Загружаем данные если их нет (с sampling для производительности)
    if len(thermal_data) == 0:
        csv_path = Path("thermal_layers.csv")
        if csv_path.exists():
            print(f"⏳ Загрузка данных с sampling (каждая 100-я строка)...")
            # Читаем каждую 100-ю строку для быстрой загрузки
            thermal_data = pd.read_csv(csv_path, skiprows=lambda i: i % 100 != 0)
            print(f"✓ Загружено {len(thermal_data):,} точек из {csv_path.name}")
    
    if len(thermal_data) == 0:
        return HTMLResponse(f"""
        <html><head><meta charset="UTF-8"><title>Нет данных - KvadroView</title>{CSS}</head>
        <body><div class="container">
            <header><h1>⚠️ Нет данных</h1></header>
            {get_header_menu("map")}
            <div class="content-box">
                <p>Сначала загрузите данные!</p>
                <a href="/upload" class="btn">📁 Загрузить данные</a>
            </div>
        </div></body></html>
        """)
    
    # Фильтруем данные с GPS
    gps_data = thermal_data[thermal_data['latitude'].notna() & thermal_data['longitude'].notna()]
    
    if len(gps_data) == 0:
        return HTMLResponse("<p>Нет GPS данных</p>")
    
    # Центр карты
    center_lat, center_lon = gps_data['latitude'].mean(), gps_data['longitude'].mean()
    
    # Создаем карту
    m = folium.Map(location=[center_lat, center_lon], zoom_start=16)
    
    # Ищем ортофотоплан
    try:
        # Пробуем исправленный JSON
        json_file = 'orthomosaic_tiles_fixed.json' if Path('orthomosaic_tiles_fixed.json').exists() else 'orthomosaic_tiles.json'
        with open(json_file, 'r', encoding='utf-8') as f:
            tiles_data = json.load(f)
            if tiles_data:
                # Берем самый большой по размеру
                ortho_tile = max([t for t in tiles_data if 'p.tif' in t['path']], key=lambda x: x['width'] * x['height'])
                orthomosaic_path = ortho_tile['path']
                bounds_data = ortho_tile['bounds']
                
                # Проверяем существование файла
                if not Path(orthomosaic_path).exists():
                    print(f"Ортофотоплан не найден: {orthomosaic_path}")
                    raise FileNotFoundError(f"File not found: {orthomosaic_path}")
                
                # Добавляем ортофотоплан как подложку
                folium.raster_layers.ImageOverlay(
                    image=orthomosaic_path,
                    bounds=[[bounds_data['south'], bounds_data['west']], 
                           [bounds_data['north'], bounds_data['east']]],
                    opacity=0.8,
                    name='📸 Ортофотоплан с дрона',
                    overlay=False,
                    control=True
                ).add_to(m)
                print(f"✓ Добавлен ортофотоплан: {orthomosaic_path}")
    except Exception as e:
        print(f"Не удалось загрузить ортофотоплан: {e}")
    
    # Добавляем спутниковую подложку
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',
        attr='Esri',
        name='Спутник',
        overlay=False,
        control=True
    ).add_to(m)
    
    # Выборка данных для HeatMap
    if len(gps_data) > 10000:
        # Умная выборка
        gps_data = gps_data.copy()
        gps_data['group'] = (gps_data['latitude'] * 100000).round() * 1000 + (gps_data['longitude'] * 100000).round()
        sample_data = gps_data.groupby('group').first().reset_index()
        if len(sample_data) > 10000:
            sample_data = sample_data.sample(10000)
    else:
        sample_data = gps_data
    
    # HeatMap с температурой
    heat_data = [[row['latitude'], row['longitude'], row['temperature']] 
                  for _, row in sample_data.iterrows()]
    
    HeatMap(heat_data, radius=25, blur=10, gradient={
        0.0: 'blue',
        0.2: 'cyan',
        0.4: 'green',
        0.6: 'yellow',
        0.8: 'orange',
        1.0: 'red'
    }).add_to(m)
    
    # Маркеры с цифровыми значениями
    marker_cluster = MarkerCluster(name='🔢 Цифровые значения')
    
    # Добавляем маркеры с точными температурами
    for idx, row in sample_data.head(500).iterrows():
        html = f"""
        <div style="font-family:Arial;padding:5px;min-width:150px;">
            <p style="margin:0;font-weight:bold;color:#e74c3c;font-size:14px;">
                🌡️ {row['temperature']:.1f}°C
            </p>
            <p style="margin:5px 0;font-size:11px;color:#7f8c8d;">
                📍 {row['latitude']:.6f}, {row['longitude']:.6f}
            </p>
        </div>
        """
        
        # Цвет по температуре
        temp = row['temperature']
        if temp < 0:
            icon_color = 'blue'
        elif temp < 20:
            icon_color = 'green'
        elif temp < 40:
            icon_color = 'yellow'
        elif temp < 60:
            icon_color = 'orange'
        else:
            icon_color = 'red'
        
        marker_cluster.add_child(
            folium.Marker(
                [row['latitude'], row['longitude']],
                popup=folium.Popup(html, max_width=200),
                icon=folium.Icon(color=icon_color, icon='info-sign', prefix='fa')
            )
        )
    
    marker_cluster.add_to(m)
    
    # Контрол слоев
    folium.LayerControl().add_to(m)
    
    # Сохраняем
    map_html = m._repr_html_()
    
    return HTMLResponse(f"""
    <!DOCTYPE html>
    <html><head><meta charset="UTF-8"><title>Карта - KvadroView</title>{CSS}</head>
    <body>
    <div class="container">
        <header>
            <h1>🗺️ Термальная карта</h1>
            <p>Ортофотоплан + цифровые значения температур</p>
        </header>
        {get_header_menu("map")}
        <div class="content-box">
            <p>Точек на карте: {len(sample_data):,} из {len(gps_data):,} | 
               Средняя температура: {gps_data['temperature'].mean():.1f}°C</p>
        </div>
    </div>
    {map_html}
    </body></html>
    """)


@app.get("/bands")
async def bands_page(num_bands: int = 10):
    """Карта с температурными полосами"""
    global thermal_data
    
    # Загружаем данные если их нет (с sampling для производительности)
    if len(thermal_data) == 0:
        csv_path = Path("thermal_layers.csv")
        if csv_path.exists():
            print(f"⏳ Загрузка данных с sampling (каждая 100-я строка)...")
            # Читаем каждую 100-ю строку для быстрой загрузки
            thermal_data = pd.read_csv(csv_path, skiprows=lambda i: i % 100 != 0)
            print(f"✓ Загружено {len(thermal_data):,} точек из {csv_path.name}")
    
    if len(thermal_data) == 0:
        return HTMLResponse(f"""
        <html><head><meta charset="UTF-8"><title>Нет данных - KvadroView</title>{CSS}</head>
        <body><div class="container">
            <header><h1>⚠️ Нет данных</h1></header>
            {get_header_menu("bands")}
            <div class="content-box">
                <p>Сначала загрузите данные!</p>
                <a href="/upload" class="btn">📁 Загрузить данные</a>
            </div>
        </div></body></html>
        """)
    
    # Создаем визуализацию с полосами
    try:
        # Сохраняем текущие данные во временный CSV
        temp_csv = "temp_thermal_data.csv"
        thermal_data.to_csv(temp_csv, index=False)
        
        # Создаем визуализатор
        visualizer = ThermalBandVisualizer(temp_csv)
        visualizer.load_data()
        
        # Создаем полосы
        band_edges = visualizer.create_temperature_bands(num_bands)
        
        # Центр карты
        gps_data = thermal_data[thermal_data['latitude'].notna() & thermal_data['longitude'].notna()]
        center_lat = gps_data['latitude'].mean()
        center_lon = gps_data['longitude'].mean()
        
        # Создаем карту
        m = folium.Map(location=[center_lat, center_lon], zoom_start=16)
        
        # Добавляем ортофотоплан
        try:
            json_file = 'orthomosaic_tiles_fixed.json' if Path('orthomosaic_tiles_fixed.json').exists() else 'orthomosaic_tiles.json'
            if Path(json_file).exists():
                with open(json_file, 'r', encoding='utf-8') as f:
                    tiles_data = json.load(f)
                    if tiles_data:
                        ortho_tile = max([t for t in tiles_data if 'p.tif' in t['path']], key=lambda x: x['width'] * x['height'])
                        bounds_data = ortho_tile['bounds']
                        
                        if Path(ortho_tile['path']).exists():
                            folium.raster_layers.ImageOverlay(
                                image=ortho_tile['path'],
                                bounds=[[bounds_data['south'], bounds_data['west']], 
                                       [bounds_data['north'], bounds_data['east']]],
                                opacity=0.7,
                                name='📸 Ортофотоплан',
                                overlay=False,
                                control=True
                            ).add_to(m)
        except Exception as e:
            print(f"⚠️ Не удалось загрузить ортофотоплан: {e}")
        
        # Добавляем спутниковую подложку
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='🛰️ Спутник',
            overlay=False,
            control=True
        ).add_to(m)
        
        # Создаем группы для каждой полосы
        band_groups = {}
        for i in range(num_bands):
            band_groups[i] = folium.FeatureGroup(
                name=f'🌡️ Полоса {i+1}: {band_edges[i]:.1f}-{band_edges[i+1]:.1f}°C',
                show=True
            )
        
        # Группируем точки по сетке
        grid_size = 0.0001
        visualizer.data['lat_grid'] = (visualizer.data['latitude'] / grid_size).round() * grid_size
        visualizer.data['lon_grid'] = (visualizer.data['longitude'] / grid_size).round() * grid_size
        
        grouped = visualizer.data.groupby(['lat_grid', 'lon_grid', 'band']).agg({
            'temperature': ['min', 'max', 'mean', 'count']
        }).reset_index()
        
        grouped.columns = ['lat', 'lon', 'band', 'temp_min', 'temp_max', 'temp_mean', 'count']
        
        # Ограничиваем количество точек для производительности
        if len(grouped) > 5000:
            grouped = grouped.sample(5000)
        
        # Добавляем маркеры
        for band_idx in range(num_bands):
            band_data = grouped[grouped['band'] == band_idx]
            color = visualizer.get_band_color(band_idx, num_bands)
            
            for _, row in band_data.iterrows():
                folium.CircleMarker(
                    location=[row['lat'], row['lon']],
                    radius=6,
                    color=color,
                    fill=True,
                    fillColor=color,
                    fillOpacity=0.8,
                    weight=1,
                    popup=folium.Popup(
                        f"<div style='font-family:Arial;padding:5px;'>"
                        f"<b>🌡️ Полоса {band_idx+1}</b><br>"
                        f"Средняя: {row['temp_mean']:.1f}°C<br>"
                        f"Диапазон: {row['temp_min']:.1f} - {row['temp_max']:.1f}°C<br>"
                        f"Точек: {int(row['count'])}"
                        f"</div>",
                        max_width=250
                    ),
                    tooltip=f"{row['temp_mean']:.1f}°C"
                ).add_to(band_groups[band_idx])
        
        # Добавляем группы на карту
        for group in band_groups.values():
            group.add_to(m)
        
        # Легенда
        legend_html = '''
        <div style="
            position: fixed; 
            bottom: 50px; 
            right: 50px; 
            width: 220px; 
            background-color: white; 
            border: 2px solid grey; 
            border-radius: 10px;
            z-index: 9999; 
            font-size: 13px;
            padding: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        ">
        <p style="margin: 0 0 10px 0; font-weight: bold; text-align: center; color: #333;">
            🌡️ Температурные полосы
        </p>
        <div style="max-height: 350px; overflow-y: auto;">
        '''
        
        for i in range(num_bands):
            color = visualizer.get_band_color(i, num_bands)
            legend_html += f'''
            <div style="margin: 5px 0; display: flex; align-items: center;">
                <div style="
                    width: 28px; 
                    height: 18px; 
                    background-color: {color}; 
                    border: 1px solid #333;
                    margin-right: 8px;
                "></div>
                <span style="color: #333; font-size: 11px;">{band_edges[i]:.1f} - {band_edges[i+1]:.1f}°C</span>
            </div>
            '''
        
        legend_html += '</div></div>'
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # Контроль слоев
        folium.LayerControl(collapsed=False).add_to(m)
        
        # Удаляем временный файл
        if Path(temp_csv).exists():
            Path(temp_csv).unlink()
        
        map_html = m._repr_html_()
        
        # Форма для изменения количества полос
        controls_html = f"""
        <div class="content-box" style="margin-bottom: 20px;">
            <form action="/bands" method="get" style="display: flex; align-items: center; gap: 15px;">
                <label for="num_bands" style="font-weight: bold;">Количество полос:</label>
                <input type="number" id="num_bands" name="num_bands" value="{num_bands}" min="3" max="20" 
                       style="padding: 8px; border-radius: 5px; border: 1px solid #ddd; width: 80px; color: #333;">
                <button type="submit" class="btn" style="margin: 0;">Обновить</button>
            </form>
            <p style="margin-top: 10px; opacity: 0.8; font-size: 14px;">
                Температурных полос: {num_bands} | 
                Точек на карте: {len(grouped):,} | 
                Средняя: {gps_data['temperature'].mean():.1f}°C
            </p>
        </div>
        """
        
        return HTMLResponse(f"""
        <!DOCTYPE html>
        <html><head><meta charset="UTF-8"><title>Карта с полосами - KvadroView</title>{CSS}</head>
        <body>
        <div class="container">
            <header>
                <h1>🌈 Термальная карта (Полосы)</h1>
                <p>Визуализация температур в виде цветных полос/лент</p>
            </header>
            {get_header_menu("bands")}
            {controls_html}
        </div>
        {map_html}
        </body></html>
        """)
        
    except Exception as e:
        import traceback
        return HTMLResponse(f"""
        <html><head><meta charset="UTF-8"><title>Ошибка - KvadroView</title>{CSS}</head>
        <body><div class="container">
            <header><h1>❌ Ошибка</h1></header>
            {get_header_menu("bands")}
            <div class="content-box">
                <p>Не удалось создать карту с полосами:</p>
                <pre style="background: #2c3e50; padding: 15px; border-radius: 5px; overflow-x: auto;">{traceback.format_exc()}</pre>
                <a href="/map" class="btn">🗺️ Попробовать обычную карту</a>
            </div>
        </div></body></html>
        """)


@app.get("/interactive")
async def interactive_page():
    """УЛУЧШЕННАЯ интерактивная карта"""
    global thermal_data
    
    # Проверяем наличие готового файла
    interactive_file = Path("enhanced_thermal_map.html")
    
    if not interactive_file.exists():
        # Создаем карту
        csv_path = Path("thermal_layers.csv")
        if not csv_path.exists():
            return HTMLResponse(f"""
            <html><head><meta charset="UTF-8"><title>Нет данных - KvadroView</title>{CSS}</head>
            <body><div class="container">
                <header><h1>⚠️ Нет данных</h1></header>
                {get_header_menu("interactive")}
                <div class="content-box">
                    <p>Сначала загрузите данные!</p>
                    <a href="/upload" class="btn">📁 Загрузить данные</a>
                </div>
            </div></body></html>
            """)
        
        # Создаем улучшенную карту
        try:
            from thermal_enhanced_map import EnhancedThermalMap
            print("⏳ Создание УЛУЧШЕННОЙ карты...")
            mapper = EnhancedThermalMap()
            mapper.create_enhanced_map()
            print("✓ Улучшенная карта создана!")
        except Exception as e:
            import traceback
            return HTMLResponse(f"""
            <html><head><meta charset="UTF-8"><title>Ошибка - KvadroView</title>{CSS}</head>
            <body><div class="container">
                <header><h1>❌ Ошибка</h1></header>
                {get_header_menu("interactive")}
                <div class="content-box">
                    <p>Не удалось создать карту:</p>
                    <pre style="background: #2c3e50; padding: 15px; border-radius: 5px; overflow-x: auto;">{traceback.format_exc()}</pre>
                </div>
            </div></body></html>
            """)
    
    # Читаем готовую карту
    try:
        with open(interactive_file, 'r', encoding='utf-8') as f:
            map_html = f.read()
        
        # Оборачиваем в наш интерфейс
        return HTMLResponse(f"""
        <!DOCTYPE html>
        <html><head><meta charset="UTF-8"><title>🚁 УЛУЧШЕННАЯ Карта - KvadroView</title>{CSS}
        <style>
        .content-box {{margin-bottom: 10px;}}
        iframe {{border: none; border-radius: 10px; box-shadow: 0 5px 15px rgba(0,0,0,0.3);}}
        .feature-badge {{
            display: inline-block;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 5px 12px;
            border-radius: 20px;
            margin: 3px;
            font-size: 12px;
            font-weight: bold;
        }}
        </style>
        </head>
        <body>
        <div class="container">
            <header>
                <h1>🚁 УЛУЧШЕННАЯ Интерактивная Карта</h1>
                <p>✨ Яркий ортофотоплан + Цветовые зоны + Крупные маркеры + Инструменты</p>
            </header>
            {get_header_menu("interactive")}
            <div class="content-box">
                <p style="text-align:center; line-height: 2;">
                    <span class="feature-badge">📸 Яркий ортофотоплан 100%</span>
                    <span class="feature-badge">🌈 5 температурных зон</span>
                    <span class="feature-badge">🔥 Крупные горячие точки</span>
                    <span class="feature-badge">🗺️ MiniMap</span>
                    <span class="feature-badge">📏 Измерения</span>
                    <span class="feature-badge">⛶ Fullscreen</span>
                </p>
                <p style="text-align:center; margin-top: 10px;">
                    💡 <b>Управление:</b> Переключайте слои справа • Используйте инструменты слева • Кликайте на точки для деталей
                </p>
            </div>
        </div>
        <iframe src="/interactive_map_content" width="100%" height="900px"></iframe>
        </body></html>
        """)
    except Exception as e:
        return HTMLResponse(f"""
        <html><head><meta charset="UTF-8"><title>Ошибка - KvadroView</title>{CSS}</head>
        <body><div class="container">
            <header><h1>❌ Ошибка загрузки</h1></header>
            {get_header_menu("interactive")}
            <div class="content-box">
                <p>Ошибка: {str(e)}</p>
                <a href="/upload" class="btn">↻ Перезагрузить данные</a>
            </div>
        </div></body></html>
        """)


@app.get("/interactive_map_content")
async def interactive_map_content():
    """Возвращает содержимое улучшенной карты"""
    from fastapi.responses import FileResponse
    return FileResponse("enhanced_thermal_map.html", media_type='text/html')


@app.get("/enhanced_ortho.png")
async def enhanced_ortho():
    """Возвращает улучшенный ортофотоплан"""
    from fastapi.responses import FileResponse
    ortho_file = Path("enhanced_ortho.png")
    if ortho_file.exists():
        return FileResponse("enhanced_ortho.png", media_type='image/png')
    else:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Orthophoto not found")


@app.get("/temp_ortho.png")
async def temp_ortho():
    """Возвращает старый ортофотоплан (для совместимости)"""
    from fastapi.responses import FileResponse
    ortho_file = Path("temp_ortho.png")
    if ortho_file.exists():
        return FileResponse("temp_ortho.png", media_type='image/png')
    else:
        # Пытаемся вернуть enhanced версию
        return await enhanced_ortho()


if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*70)
    print("KvadroView - Thermal Analysis with Orthomosaic")
    print("="*70)
    print("Open: http://localhost:8001")
    print("="*70 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8001)

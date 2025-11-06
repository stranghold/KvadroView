"""
Финальная рабочая версия KvadroView Web Interface
Простая, быстрая, с темной темой
"""

from fastapi import FastAPI, Form, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from pathlib import Path
import pandas as pd
import os
import sys
import io

# Кодировка
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from thermal_layer_extractor import process_multiple_images
from zip_processor import ZIPProcessor
import folium
from folium.plugins import HeatMap

app = FastAPI(title="KvadroView")

# Глобальное хранилище
thermal_data = pd.DataFrame()


def get_css():
    """CSS стили с темной темой"""
    return """
    *{margin:0;padding:0;box-sizing:border-box;}
    body{font-family:'Segoe UI',Tahoma,Arial,sans-serif;background:#1a1a2e;color:#ecf0f1;min-height:100vh;}
    .container{max-width:1200px;margin:0 auto;padding:20px;}
    header{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:40px;border-radius:15px;margin-bottom:30px;box-shadow:0 10px 30px rgba(0,0,0,0.3);}
    h1{font-size:2.5em;margin-bottom:10px;}
    .subtitle{opacity:0.9;font-size:1.1em;}
    .menu{display:flex;gap:15px;margin:30px 0;flex-wrap:wrap;}
    .btn{padding:15px 30px;background:#2c3e50;color:white;text-decoration:none;border-radius:10px;transition:all 0.3s;display:inline-block;}
    .btn:hover{background:#34495e;transform:translateY(-2px);box-shadow:0 5px 15px rgba(0,0,0,0.3);}
    .content-box{background:#16213e;padding:30px;border-radius:15px;margin-bottom:20px;box-shadow:0 5px 20px rgba(0,0,0,0.2);}
    .stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:20px;margin:20px 0;}
    .stat-card{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:30px;border-radius:10px;text-align:center;}
    .stat-value{font-size:2.5em;font-weight:bold;margin:15px 0;}
    .stat-label{opacity:0.9;font-size:1.1em;}
    .form-group{margin:20px 0;}
    label{display:block;margin-bottom:8px;font-weight:600;color:#3498db;}
    input,select{width:100%;padding:12px;background:#1a1a2e;border:2px solid #34495e;border-radius:8px;color:white;font-size:14px;}
    button{padding:15px 35px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;border:none;border-radius:10px;cursor:pointer;font-size:16px;font-weight:600;}
    button:hover{transform:translateY(-2px);box-shadow:0 10px 25px rgba(102,126,234,0.4);}
    .status-bar{background:#2c3e50;padding:20px;border-radius:10px;margin:20px 0;}
    .progress-bar{width:100%;height:30px;background:#1a1a2e;border-radius:15px;overflow:hidden;margin-top:10px;}
    .progress-fill{height:100%;background:linear-gradient(90deg,#3498db,#2980b9);transition:width 0.3s;display:flex;align-items:center;justify-content:center;color:white;font-weight:bold;}
    """


@app.get("/")
async def index():
    """Главная"""
    return HTMLResponse(f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><title>KvadroView</title>
<style>{get_css()}</style></head>
<body>
<div class="container">
    <header>
        <h1>KvadroView</h1>
        <p class="subtitle">Thermal Analysis - DJI Mavic 3T</p>
    </header>
    <div class="menu">
        <a href="/" class="btn">Home</a>
        <a href="/upload" class="btn">Upload Data</a>
        <a href="/map" class="btn">Map</a>
    </div>
    <div class="content-box">
        <div class="stat-grid">
            <div class="stat-card"><div class="stat-value" id="total">0</div><div class="stat-label">Points</div></div>
            <div class="stat-card"><div class="stat-value" id="avg">-</div><div class="stat-label">Avg Temp</div></div>
            <div class="stat-card"><div class="stat-value" id="max">-</div><div class="stat-label">Max Temp</div></div>
            <div class="stat-card"><div class="stat-value" id="min">-</div><div class="stat-label">Min Temp</div></div>
        </div>
    </div>
</div>
<script>
fetch('/api/stats').then(r=>r.json()).then(d=>{{
    document.getElementById('total').textContent=d.total||0;
    document.getElementById('avg').textContent=d.avg_temp?d.avg_temp.toFixed(1)+'C':'-';
    document.getElementById('max').textContent=d.max_temp?d.max_temp.toFixed(1)+'C':'-';
    document.getElementById('min').textContent=d.min_temp?d.min_temp.toFixed(1)+'C':'-';
}}).catch(()=>{{}});
</script>
</body></html>
    """)


@app.get("/upload")
async def upload():
    """Страница загрузки"""
    dirs = []
    for item in Path(".").iterdir():
        if item.is_dir() and not item.name.startswith(('.', '__')) and len(list(item.glob("*.JPG"))) > 0:
            dirs.append(item.name)
    
    dirs_html = ''.join([f'<option value="{d}">{d}</option>' for d in dirs])
    
    return HTMLResponse(f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><title>Upload - KvadroView</title>
<style>{get_css()}</style></head>
<body>
<div class="container">
    <header><h1>Upload Thermal Data</h1></header>
    <a href="/" class="btn">Back</a>
    
    <div class="content-box">
        <h2>From Directory</h2>
        <form onsubmit="handleDir(event)">
            <div class="form-group">
                <label>Directory:</label>
                <select name="directory" required>{dirs_html}</select>
            </div>
            <div class="form-group">
                <label>Sample Rate:</label>
                <select name="sample_rate">
                    <option value="20" selected>20 - Recommended</option>
                    <option value="10">10 - High detail</option>
                    <option value="50">50 - Fast</option>
                </select>
            </div>
            <button type="submit">Process Directory</button>
        </form>
    </div>
    
    <div class="content-box">
        <h2>From ZIP</h2>
        <form onsubmit="handleZip(event)">
            <div class="form-group">
                <label>ZIP File:</label>
                <input type="file" accept=".zip" name="file" required>
            </div>
            <button type="submit">Upload ZIP</button>
        </form>
    </div>
    
    <div class="status-bar" id="status" style="display:none;">
        <div id="statusText">Processing...</div>
        <div class="progress-bar"><div class="progress-fill" id="progress" style="width:0%">0%</div></div>
    </div>
</div>
<script>
function updateStatus(msg, pct){{
    document.getElementById('status').style.display='block';
    document.getElementById('statusText').textContent=msg;
    document.getElementById('progress').style.width=pct+'%';
    document.getElementById('progress').textContent=pct+'%';
}}
async function handleDir(e){{
    e.preventDefault();
    updateStatus('Processing...',10);
    const fd=new FormData(e.target);
    try{{
        const r=await fetch('/api/process-dir',{{method:'POST',body:fd}});
        const d=await r.json();
        if(d.success){{updateStatus('Success!',100);setTimeout(()=>window.location='/map',2000);}}
        else{{updateStatus('Error: '+d.message,0);}}
    }}catch(err){{updateStatus('Error: '+err.message,0);}}
}}
async function handleZip(e){{
    e.preventDefault();
    updateStatus('Uploading ZIP...',20);
    const fd=new FormData(e.target);
    try{{
        const r=await fetch('/api/process-zip',{{method:'POST',body:fd}});
        const d=await r.json();
        if(d.success){{updateStatus('Success!',100);setTimeout(()=>window.location='/map',2000);}}
        else{{updateStatus('Error: '+d.message,0);}}
    }}catch(err){{updateStatus('Error: '+err.message,0);}}
}}
</script>
</body></html>
    """)


@app.post("/api/process-dir")
async def process_dir(directory: str = Form(...), sample_rate: int = Form(20)):
    """Обработка директории"""
    global thermal_data
    try:
        thermal_data = process_multiple_images(directory, sample_rate=sample_rate)
        if len(thermal_data) > 0:
            return JSONResponse({"success":True,"message":f"Processed {len(thermal_data)} points"})
        return JSONResponse({"success":False,"message":"No data"}, status_code=400)
    except Exception as e:
        return JSONResponse({"success":False,"message":str(e)}, status_code=500)


@app.post("/api/process-zip")
async def process_zip(file: UploadFile = File(...), sample_rate: int = Form(10)):
    """Обработка ZIP"""
    global thermal_data
    try:
        temp = f"temp_{file.filename}"
        with open(temp, "wb") as f:
            import shutil
            shutil.copyfileobj(file.file, f)
        
        processor = ZIPProcessor()
        thermal_data = processor.extract_and_process(temp, sample_rate=int(sample_rate))
        processor.cleanup()
        if os.path.exists(temp):
            os.remove(temp)
            
        if len(thermal_data) > 0:
            return JSONResponse({"success":True,"message":f"Processed {len(thermal_data)} points"})
        return JSONResponse({"success":False,"message":"No data"}, status_code=400)
    except Exception as e:
        return JSONResponse({"success":False,"message":str(e)}, status_code=500)


@app.get("/api/stats")
async def stats():
    """Статистика"""
    global thermal_data
    
    # Если данных нет в памяти, пытаемся загрузить из CSV
    if len(thermal_data) == 0:
        csv_path = Path("thermal_layers.csv")
        if csv_path.exists():
            try:
                thermal_data = pd.read_csv(csv_path)
                print(f"Loaded {len(thermal_data)} points from CSV for stats")
            except Exception as e:
                print(f"Error loading CSV: {e}")
    
    if len(thermal_data) == 0:
        return JSONResponse({"total":0, "avg_temp":0, "max_temp":0, "min_temp":0})
    
    return JSONResponse({
        "total":len(thermal_data),
        "avg_temp":float(thermal_data['temperature'].mean()),
        "max_temp":float(thermal_data['temperature'].max()),
        "min_temp":float(thermal_data['temperature'].min())
    })


@app.get("/map")
async def map():
    """Карта с подложкой и интерактивными подсказками"""
    global thermal_data
    
    # Если данных нет в памяти, пытаемся загрузить из CSV
    if len(thermal_data) == 0:
        # Сначала пробуем детальные данные
        csv_path = Path("thermal_layers_detailed.csv")
        if not csv_path.exists():
            csv_path = Path("thermal_layers.csv")
        
        if csv_path.exists():
            try:
                thermal_data = pd.read_csv(csv_path)
                print(f"Loaded {len(thermal_data)} points from {csv_path}")
            except Exception as e:
                print(f"Error loading CSV: {e}")
                return HTMLResponse('<div style="padding:50px;text-align:center;background:#1a1a2e;color:#fff;"><h2>Error Loading Data</h2><p>' + str(e) + '</p><a href="/upload" style="color:#3498db;">Upload Data</a></div>')
        else:
            return HTMLResponse('<div style="padding:50px;text-align:center;background:#1a1a2e;color:#fff;"><h2>No Data</h2><a href="/upload" style="color:#3498db;">Upload Data</a></div>')
    
    gps_data = thermal_data[thermal_data['latitude'].notna() & thermal_data['longitude'].notna()]
    if len(gps_data) == 0:
        return HTMLResponse('<div style="padding:50px;text-align:center;background:#1a1a2e;color:#fff;"><h2>No GPS Data</h2></div>')
    
    center_lat, center_lon = gps_data['latitude'].mean(), gps_data['longitude'].mean()
    
    print(f"Creating map with {len(gps_data)} GPS points")
    print(f"Center: {center_lat:.6f}, {center_lon:.6f}")
    
    # Создаем карту со спутниковой подложкой
    m = folium.Map(location=[center_lat, center_lon], zoom_start=15)
    
    # Добавляем слои подложки
    folium.TileLayer('OpenStreetMap').add_to(m)
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Esri',
        name='Satellite',
        overlay=False,
        control=True
    ).add_to(m)
    
    # Группируем данные по координатам для нормализации отображения
    # Берем сэмпл для производительности (максимум 10,000 точек)
    if len(gps_data) > 10000:
        # Умная выборка: берем по одной точке на каждую десятую долю градуса
        gps_data = gps_data.copy()
        gps_data['group_lat'] = (gps_data['latitude'] * 100000).round()
        gps_data['group_lon'] = (gps_data['longitude'] * 100000).round()
        sample_data = gps_data.groupby(['group_lat', 'group_lon']).first().reset_index()
        # Если всё равно много, случайная выборка
        if len(sample_data) > 10000:
            sample_data = sample_data.sample(10000)
    else:
        sample_data = gps_data
    
    # Группируем по ближайшим координатам для создания кластеров
    sample_data = sample_data.copy()
    sample_data['lat_rounded'] = (sample_data['latitude'] * 1000).round() / 1000
    sample_data['lon_rounded'] = (sample_data['longitude'] * 1000).round() / 1000
    
    # Добавляем HeatMap
    heat_data = [[row['lat_rounded'], row['lon_rounded'], row['temperature']] 
                  for _, row in sample_data.iterrows()]
    
    HeatMap(heat_data, radius=30, blur=15, gradient={
        0.0: 'blue',
        0.2: 'cyan',
        0.4: 'lime',
        0.6: 'yellow',
        0.8: 'orange',
        1.0: 'red'
    }).add_to(m)
    
    # Добавляем маркеры для кликабельного просмотра
    marker_cluster = folium.plugins.MarkerCluster(name='Детали', overlay=True)
    
    # Выбираем уникальные точки для маркеров
    unique_points = sample_data.groupby(['lat_rounded', 'lon_rounded']).agg({
        'temperature': ['min', 'max', 'mean'],
        'filename': 'first'
    }).reset_index()
    
    unique_points.columns = ['lat_rounded', 'lon_rounded', 'temp_min', 'temp_max', 'temp_mean', 'filename']
    
    # Ищем первый JPG файл для примера
    example_img_path = None
    try:
        import os
        for root, dirs, files in os.walk('.'):
            for file in files:
                if file.endswith(('.jpg', '.JPG')) and 'DJI' in file:
                    example_img_path = os.path.join(root, file)
                    break
            if example_img_path:
                break
    except:
        pass
    
    # Добавляем маркеры с popup и изображениями
    for idx, row in unique_points.head(500).iterrows():  # Ограничиваем до 500 маркеров
        # Создаем popup с температурой и координатами
        html_popup = f"""
        <div style="font-family: Arial; padding: 10px;">
            <h4 style="margin: 0 0 10px 0;">📊 Температура</h4>
            <p style="margin: 5px 0; font-size: 14px;"><b>🌡️ Средняя:</b> {row['temp_mean']:.1f}°C</p>
            <p style="margin: 5px 0; font-size: 14px;"><b>🔥 Макс:</b> {row['temp_max']:.1f}°C</p>
            <p style="margin: 5px 0; font-size: 14px;"><b>❄️ Мин:</b> {row['temp_min']:.1f}°C</p>
            <hr style="margin: 10px 0;">
            <p style="margin: 5px 0; font-size: 11px;"><b>📍 Координаты:</b></p>
            <p style="margin: 5px 0; font-size: 11px; color: #555;">{row['lat_rounded']:.6f}, {row['lon_rounded']:.6f}</p>
        </div>
        """
        
        # Определяем цвет иконки по температуре
        if row['temp_mean'] > 50:
            icon_color = 'red'
        elif row['temp_mean'] > 20:
            icon_color = 'orange'
        elif row['temp_mean'] > 0:
            icon_color = 'lightblue'
        else:
            icon_color = 'blue'
        
        folium.Marker(
            location=[row['lat_rounded'], row['lon_rounded']],
            popup=folium.Popup(html_popup, max_width=300, max_height=400),
            tooltip=f"🌡️ {row['temp_mean']:.1f}°C | 📍 [{row['lat_rounded']:.6f}, {row['lon_rounded']:.6f}]",
            icon=folium.Icon(color=icon_color, icon='info-sign', prefix='fa')
        ).add_to(marker_cluster)
    
    marker_cluster.add_to(m)
    
    # Добавляем ортофотоплан с дрона как подложку, если найден
    try:
        from drone_basemap_handler import find_orthomosaic_files
        orthomosaics = find_orthomosaic_files(".")
        if orthomosaics:
            print(f"✓ Found orthomosaic: {orthomosaics[0]}")
            # Добавляем как ImageOverlay
            import rasterio
            with rasterio.open(orthomosaics[0]) as src:
                bounds = src.bounds
                folium.raster_layers.ImageOverlay(
                    image=str(orthomosaics[0]),
                    bounds=[
                        [bounds.bottom, bounds.left],
                        [bounds.top, bounds.right]
                    ],
                    opacity=0.7,
                    name='Ортофотоплан с дрона',
                    overlay=True
                ).add_to(m)
                print("✓ Added drone orthomosaic as overlay")
    except Exception as e:
        print(f"Could not add orthomosaic: {e}")
    
    # Добавляем контрол слоев
    folium.LayerControl().add_to(m)
    
    # Сохраняем карту
    m.save("thermal_map.html")
    print(f"Map saved to thermal_map.html")
    return FileResponse("thermal_map.html", media_type='text/html')


if __name__ == "__main__":
    import uvicorn
    print("\n"+"="*70)
    print("KvadroView - Thermal Analysis Server")
    print("="*70)
    print("Open: http://localhost:8000")
    print("="*70+"\n")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

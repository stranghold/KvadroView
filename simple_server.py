"""
Простой рабочий веб-сервер для KvadroView
Полностью рабочая версия с темной темой
"""

from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from pathlib import Path
import pandas as pd
import shutil
import os
import sys
import io

# Настройка кодировки
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from thermal_layer_extractor import process_multiple_images
from zip_processor import ZIPProcessor
import folium
from folium.plugins import HeatMap

app = FastAPI(title="KvadroView")

# Глобальное хранилище данных
thermal_data = pd.DataFrame()


@app.get("/")
async def index():
    """Главная страница"""
    return HTMLResponse(get_home_page())


@app.get("/upload")
async def upload_page():
    """Страница загрузки"""
    return HTMLResponse(get_upload_page())


@app.get("/map")
async def map_page(request: Request):
    """Страница карты"""
    global thermal_data
    
    if len(thermal_data) == 0:
        return HTMLResponse("""
        <div class="container">
            <header><h1>KvadroView</h1></header>
            <div style="padding:50px; text-align:center;">
                <h2>No Data</h2>
                <p>Please upload data first</p>
                <a href="/upload" style="margin:20px; padding:15px 30px; background:#667eea; color:white; text-decoration:none; border-radius:10px;">Upload Data</a>
            </div>
        </div>
        """)
    
    # Создаем карту
    gps_data = thermal_data[thermal_data['latitude'].notna() & thermal_data['longitude'].notna()]
    
    if len(gps_data) == 0:
        return HTMLResponse("<div style='padding:50px; text-align:center;'><h2>No GPS data</h2></div>")
    
    center_lat = gps_data['latitude'].mean()
    center_lon = gps_data['longitude'].mean()
    
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=15,
        tiles='cartodb dark_matter'
    )
    
    # Тепловая карта
    heat_data = [[row['latitude'], row['longitude'], row['temperature']] 
                  for _, row in gps_data.iterrows()]
    HeatMap(heat_data, radius=30, blur=15).add_to(m)
    
    m.save("thermal_map.html")
    
    # Возвращаем карту в HTML обертке
    map_html = open("thermal_map.html", "r", encoding='utf-8').read()
    return HTMLResponse(map_html)


@app.post("/api/upload")
async def upload_data(directory: str = Form(...), sample_rate: int = Form(10)):
    """Загрузка данных из директории"""
    global thermal_data
    
    try:
        print(f"Processing directory: {directory}, sample_rate: {sample_rate}")
        thermal_data = process_multiple_images(directory, sample_rate=int(sample_rate))
        
        if len(thermal_data) > 0:
            return JSONResponse({
                "success": True,
                "message": f"Processed {len(thermal_data)} thermal points",
                "count": len(thermal_data)
            })
        else:
            return JSONResponse({
                "success": False,
                "message": "No data found"
            }, status_code=400)
            
    except Exception as e:
        import traceback
        return JSONResponse({
            "success": False,
            "message": str(e),
            "traceback": traceback.format_exc()
        }, status_code=500)


@app.post("/api/upload-zip")
async def upload_zip(file: UploadFile = File(...), sample_rate: int = Form(10)):
    """Загрузка ZIP архива"""
    global thermal_data
    
    try:
        temp_path = f"temp_upload.zip"
        
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        processor = ZIPProcessor()
        try:
            thermal_data = processor.extract_and_process(temp_path, sample_rate=int(sample_rate))
            
            if len(thermal_data) > 0:
                return JSONResponse({
                    "success": True,
                    "message": f"Processed {len(thermal_data)} points from ZIP",
                    "count": len(thermal_data)
                })
            else:
                return JSONResponse({
                    "success": False,
                    "message": "No thermal images in ZIP"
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


def get_home_page():
    """Главная страница с темной темой"""
    return """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>KvadroView - Thermal Analysis</title>
    <style>
        * { margin:0; padding:0; box-sizing:border-box; }
        body { font-family:'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background:#1a1a2e; color:#ecf0f1; }
        .container { max-width:1200px; margin:0 auto; padding:20px; }
        header { background:linear-gradient(135deg,#667eea 0%,#764ba2 100%); padding:40px; border-radius:15px; margin-bottom:30px; box-shadow:0 10px 30px rgba(0,0,0,0.3); }
        h1 { font-size:2.5em; margin-bottom:10px; }
        .menu { display:flex; gap:15px; margin:30px 0; flex-wrap:wrap; }
        .btn { padding:15px 30px; background:#2c3e50; color:white; text-decoration:none; border-radius:10px; transition:all 0.3s; border:2px solid transparent; }
        .btn:hover { background:#34495e; transform:translateY(-2px); box-shadow:0 5px 15px rgba(0,0,0,0.3); border-color:#3498db; }
        .content-box { background:#16213e; padding:30px; border-radius:15px; margin-bottom:20px; box-shadow:0 5px 20px rgba(0,0,0,0.2); }
        .stat-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(250px,1fr)); gap:20px; margin:20px 0; }
        .stat-card { background:linear-gradient(135deg,#667eea 0%,#764ba2 100%); padding:30px; border-radius:10px; text-align:center; }
        .stat-value { font-size:2.5em; font-weight:bold; margin:15px 0; }
        .stat-label { opacity:0.9; font-size:1.1em; }
        .info-box { background:#2c3e50; padding:20px; border-radius:10px; margin:20px 0; border-left:4px solid #3498db; }
        .status-bar { background:#2c3e50; padding:20px; border-radius:10px; margin:20px 0; display:none; }
        .progress-bar { width:100%; height:30px; background:#1a1a2e; border-radius:15px; overflow:hidden; position:relative; margin-top:10px; }
        .progress-fill { height:100%; background:linear-gradient(90deg,#3498db,#2980b9); transition:width 0.3s; display:flex; align-items:center; justify-content:center; color:white; font-weight:bold; }
        .form-group { margin:20px 0; }
        label { display:block; margin-bottom:8px; font-weight:600; color:#3498db; }
        input,select { width:100%; padding:12px; background:#1a1a2e; border:2px solid #34495e; border-radius:8px; color:white; font-size:14px; }
        button { padding:15px 35px; background:linear-gradient(135deg,#667eea 0%,#764ba2 100%); color:white; border:none; border-radius:10px; cursor:pointer; font-size:16px; font-weight:600; }
        button:hover { transform:translateY(-2px); box-shadow:0 10px 25px rgba(102,126,234,0.4); }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>KvadroView</h1>
            <p style="opacity:0.9; font-size:1.1em;">Thermal Analysis System - DJI Mavic 3T</p>
        </header>
        
        <div class="menu">
            <a href="/" class="btn">Home</a>
            <a href="/upload" class="btn">Upload Data</a>
            <a href="/map" class="btn">Map View</a>
        </div>
        
        <div class="content-box">
            <div class="stat-grid">
                <div class="stat-card">
                    <div class="stat-value" id="total">0</div>
                    <div class="stat-label">Total Points</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value" id="avg-temp">-</div>
                    <div class="stat-label">Avg Temp</div>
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
                <p>Upload thermal data from DJI Mavic 3T to visualize temperatures on interactive map.</p>
            </div>
        </div>
    </div>
    
    <script>
        fetch('/api/stats').then(r=>r.json()).then(d=>{
            document.getElementById('total').textContent=d.total||0;
            document.getElementById('avg-temp').textContent=d.avg_temp?d.avg_temp.toFixed(1)+'C':'-';
            document.getElementById('max-temp').textContent=d.max_temp?d.max_temp.toFixed(1)+'C':'-';
            document.getElementById('min-temp').textContent=d.min_temp?d.min_temp.toFixed(1)+'C':'-';
        }).catch(e=>console.log('No data yet'));
    </script>
</body>
</html>
    """


def get_upload_page():
    """Страница загрузки с темной темой"""
    # Находим директории
    available_dirs = []
    for item in Path(".").iterdir():
        if item.is_dir() and not item.name.startswith(('.', '__', '_pycache')):
            jpg_count = len(list(item.glob("*.JPG")))
            if jpg_count > 0:
                available_dirs.append((item.name, jpg_count))
    
    dirs_options = ''.join([
        f'<option value="{name}">{name} ({count} files)</option>' 
        for name, count in available_dirs
    ]) or '<option value="">No directories found</option>'
    
    return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Upload - KvadroView</title>
    <style>
        *{{margin:0;padding:0;box-sizing:border-box;}}
        body{{font-family:'Segoe UI',Tahoma,Geneva,Verdana,sans-serif;background:#1a1a2e;color:#ecf0f1;}}
        .container{{max-width:1200px;margin:0 auto;padding:20px;}}
        header{{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:40px;border-radius:15px;margin-bottom:30px;box-shadow:0 10px 30px rgba(0,0,0,0.3);}}
        h1{{font-size:2.5em;margin-bottom:10px;}}
        .btn{{padding:15px 30px;background:#2c3e50;color:white;text-decoration:none;border-radius:10px;transition:all 0.3s;display:inline-block;margin:10px;}}
        .btn:hover{{background:#34495e;transform:translateY(-2px);box-shadow:0 5px 15px rgba(0,0,0,0.3);}}
        .content-box{{background:#16213e;padding:30px;border-radius:15px;margin-bottom:20px;box-shadow:0 5px 20px rgba(0,0,0,0.2);}}
        .form-group{{margin:20px 0;}}
        label{{display:block;margin-bottom:8px;font-weight:600;color:#3498db;}}
        input,select{{width:100%;padding:12px;background:#1a1a2e;border:2px solid #34495e;border-radius:8px;color:white;font-size:14px;}}
        button{{padding:15px 35px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;border:none;border-radius:10px;cursor:pointer;font-size:16px;font-weight:600;}}
        button:hover{{transform:translateY(-2px);box-shadow:0 10px 25px rgba(102,126,234,0.4);}}
        .status-bar{{background:#2c3e50;padding:20px;border-radius:10px;margin:20px 0;}}
        .progress-bar{{width:100%;height:30px;background:#1a1a2e;border-radius:15px;overflow:hidden;margin-top:10px;}}
        .progress-fill{{height:100%;background:linear-gradient(90deg,#3498db,#2980b9);transition:width 0.3s;display:flex;align-items:center;justify-content:center;color:white;font-weight:bold;}}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>KvadroView</h1>
            <p style="opacity:0.9;">Upload Thermal Data</p>
        </header>
        
        <a href="/" class="btn">Back to Home</a>
        
        <div class="content-box">
            <h2 style="margin-bottom:20px;">From Directory</h2>
            <form id="uploadForm" onsubmit="handleUpload(event)">
                <div class="form-group">
                    <label>Select Directory:</label>
                    <select name="directory" required>
                        {dirs_options}
                    </select>
                </div>
                <div class="form-group">
                    <label>Sample Rate (recommended: 20):</label>
                    <select name="sample_rate">
                        <option value="10">10 - High detail</option>
                        <option value="20" selected>20 - Balanced (recommended)</option>
                        <option value="50">50 - Fast processing</option>
                    </select>
                </div>
                <button type="submit">Process Directory</button>
            </form>
        </div>
        
        <div class="content-box">
            <h2 style="margin-bottom:20px;">From ZIP Archive</h2>
            <form id="zipForm" onsubmit="handleZIP(event)" enctype="multipart/form-data">
                <div class="form-group">
                    <label>Select ZIP File:</label>
                    <input type="file" name="file" accept=".zip" required>
                </div>
                <div class="form-group">
                    <label>Sample Rate:</label>
                    <select name="sample_rate">
                        <option value="10">10 - High detail</option>
                        <option value="20" selected>20 - Balanced (recommended)</option>
                        <option value="50">50 - Fast processing</option>
                    </select>
                </div>
                <button type="submit">Upload & Process ZIP</button>
            </form>
        </div>
        
        <div class="status-bar" id="statusBar" style="display:none;">
            <div id="statusText">Processing...</div>
            <div class="progress-bar">
                <div class="progress-fill" id="progressFill" style="width:0%">0%</div>
            </div>
        </div>
    </div>
    
    <script>
    async function handleUpload(e) {{
        e.preventDefault();
        document.getElementById('statusBar').style.display='block';
        updateStatus('Starting processing...', 10);
        
        const form = e.target;
        const formData = new FormData(form);
        
        try {{
            const response = await fetch('/api/upload', {{
                method: 'POST',
                body: formData
            }});
            
            const result = await response.json();
            
            if (result.success) {{
                updateStatus('Success: ' + result.message, 100);
                setTimeout(() => window.location.href = '/map', 2000);
            }} else {{
                updateStatus('Error: ' + result.message, 0);
            }}
        }} catch (error) {{
            updateStatus('Error: ' + error.message, 0);
        }}
    }}
    
    async function handleZIP(e) {{
        e.preventDefault();
        document.getElementById('statusBar').style.display='block';
        updateStatus('Uploading ZIP...', 20);
        
        const form = e.target;
        const formData = new FormData(form);
        
        updateStatus('Extracting files...', 40);
        
        try {{
            const response = await fetch('/api/upload-zip', {{
                method: 'POST',
                body: formData
            }});
            
            updateStatus('Processing images...', 70);
            
            const result = await response.json();
            
            if (result.success) {{
                updateStatus('Success: ' + result.message, 100);
                setTimeout(() => window.location.href = '/map', 2000);
            }} else {{
                updateStatus('Error: ' + result.message, 0);
            }}
        }} catch (error) {{
            updateStatus('Error: ' + error.message, 0);
        }}
    }}
    
    function updateStatus(text, progress) {{
        document.getElementById('statusText').textContent = text;
        const fill = document.getElementById('progressFill');
        fill.style.width = progress + '%';
        fill.textContent = progress + '%';
    }}
    </script>
</body>
</html>
    """


@app.get("/api/stats")
async def get_stats():
    """Статистика"""
    global thermal_data
    if len(thermal_data) == 0:
        return JSONResponse({"total": 0})
    
    return JSONResponse({
        "total": len(thermal_data),
        "avg_temp": float(thermal_data['temperature'].mean()),
        "max_temp": float(thermal_data['temperature'].max()),
        "min_temp": float(thermal_data['temperature'].min())
    })


if __name__ == "__main__":
    import uvicorn
    print("="*60)
    print("KvadroView Server Starting")
    print("="*60)
    print("Open: http://localhost:8000")
    print("="*60)
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")










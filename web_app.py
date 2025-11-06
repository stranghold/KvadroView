"""
KvadroView Web Interface
Веб-интерфейс для визуализации термальных данных с реальными данными
"""

from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import pandas as pd
import zipfile
import tempfile
import shutil
from datetime import datetime
from thermal_layer_extractor import ThermalLayerExtractor, process_multiple_images
from db_exporter import ThermalDatabaseExporter
from zip_processor import ZIPProcessor
import folium
from folium.plugins import HeatMap, MarkerCluster
import webbrowser
import os
import sys
import io


# Настройка кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

app = FastAPI(title="KvadroView - Thermal Analysis Interface")


class ThermalWebInterface:
    """Класс для работы с веб-интерфейсом"""
    
    def __init__(self):
        self.extractor = ThermalLayerExtractor()
        self.data = pd.DataFrame()
        self.map_html = None
        
    def load_data_from_dir(self, image_dir: str, sample_rate: int = 20):
        """Загружает данные из директории"""
        print(f"Загрузка данных из: {image_dir}")
        self.data = process_multiple_images(image_dir, sample_rate=sample_rate)
        return len(self.data) > 0
    
    def load_data_from_csv(self, csv_path: str):
        """Загружает данные из CSV"""
        print(f"Загрузка данных из CSV: {csv_path}")
        self.data = pd.read_csv(csv_path)
        return len(self.data) > 0
    
    def create_map(self, output_path: str = "thermal_map.html") -> str:
        """Создает интерактивную карту с температурными данными"""
        if len(self.data) == 0:
            return None
        
        # Фильтруем записи с координатами
        gps_data = self.data[
            self.data['latitude'].notna() & 
            self.data['longitude'].notna()
        ]
        
        if len(gps_data) == 0:
            return None
        
        # Центр карты
        center_lat = gps_data['latitude'].mean()
        center_lon = gps_data['longitude'].mean()
        
        print(f"Создание карты: {center_lat:.6f}, {center_lon:.6f}")
        print(f"Точек на карте: {len(gps_data)}")
        
        # Создаем карту
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=15,
            tiles='OpenStreetMap'
        )
        
        # Добавляем тепловую карту
        heat_data = []
        for idx, row in gps_data.iterrows():
            heat_data.append([
                row['latitude'],
                row['longitude'],
                row['temperature']
            ])
        
        if heat_data:
            HeatMap(
                heat_data,
                name='Тепловая карта температуры',
                radius=30,
                blur=15,
                max_zoom=1
            ).add_to(m)
        
        # Добавляем маркеры с температурой
        marker_cluster = MarkerCluster(
            name='Точки измерений',
            overlay=True,
            control=True
        ).add_to(m)
        
        # Цветовая шкала
        min_temp = gps_data['temperature'].min()
        max_temp = gps_data['temperature'].max()
        temp_range = max_temp - min_temp if max_temp != min_temp else 1
        
        def get_color(temp):
            """Возвращает цвет в зависимости от температуры"""
            normalized = (temp - min_temp) / temp_range
            
            if normalized < 0.25:
                return 'blue'
            elif normalized < 0.5:
                return 'green'
            elif normalized < 0.75:
                return 'orange'
            else:
                return 'red'
        
        # Маркеры для точек с деталями
        for idx, row in gps_data.iterrows():
            temp = row['temperature']
            filename = row.get('filename', 'N/A')
            
            popup_html = f"""
            <div style="font-family: Arial; min-width: 200px;">
                <h4 style="margin: 5px 0;">{filename}</h4>
                <hr style="margin: 5px 0;">
                <p><strong>Температура:</strong> {temp:.2f}°C</p>
                <p><strong>Координаты:</strong><br>
                   Широта: {row['latitude']:.6f}<br>
                   Долгота: {row['longitude']:.6f}</p>
                <p><strong>Пиксель:</strong> ({int(row['pixel_x'])}, {int(row['pixel_y'])})</p>
                {f"<p><strong>Время:</strong> {row['timestamp']}</p>" if 'timestamp' in row else ""}
            </div>
            """
            
            icon_color = get_color(temp)
            
            folium.CircleMarker(
                location=[row['latitude'], row['longitude']],
                popup=folium.Popup(popup_html, max_width=300),
                tooltip=f"Темп: {temp:.2f}°C",
                radius=6,
                fill=True,
                color='white',
                fillColor=icon_color,
                fillOpacity=0.7,
                weight=2
            ).add_to(marker_cluster)
        
        # Добавляем легенду
        legend_html = f'''
        <div style="position: fixed; 
                    bottom: 50px; left: 50px; width: 220px; height: 180px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 10px; border-radius: 5px;">
        <h4 style="margin-top: 0;">Легенда температуры</h4>
        <p><span style="color:blue">■</span> Низкая ({min_temp + temp_range*0.25:.1f}°C)</p>
        <p><span style="color:green">■</span> Средняя</p>
        <p><span style="color:orange">■</span> Высокая</p>
        <p><span style="color:red">■</span> Очень высокая ({min_temp + temp_range*0.75:.1f}°C)</p>
        <hr>
        <p><strong>Всего точек:</strong> {len(gps_data)}</p>
        <p><strong>Диапазон:</strong> {min_temp:.1f} - {max_temp:.1f}°C</p>
        </div>
        '''
        
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # Слой контроля
        folium.LayerControl().add_to(m)
        
        # Сохраняем
        m.save(output_path)
        self.map_html = output_path
        return output_path
    
    def get_statistics(self) -> dict:
        """Возвращает статистику по данным"""
        if len(self.data) == 0:
            return {}
        
        temp_data = self.data['temperature']
        
        # Горячие точки (90+ перцентиль)
        threshold_90 = temp_data.quantile(0.9)
        hot_points = self.data[self.data['temperature'] >= threshold_90]
        
        stats = {
            'total_points': len(self.data),
            'unique_images': self.data['filename'].nunique() if 'filename' in self.data.columns else 0,
            'min_temp': float(temp_data.min()),
            'max_temp': float(temp_data.max()),
            'mean_temp': float(temp_data.mean()),
            'median_temp': float(temp_data.median()),
            'std_temp': float(temp_data.std()),
            'hot_points_count': len(hot_points),
            'hot_threshold': float(threshold_90),
            'points_with_gps': len(self.data[self.data['latitude'].notna()])
        }
        
        return stats


# Глобальный экземпляр
interface = ThermalWebInterface()


@app.get("/", response_class=HTMLResponse)
async def index():
    """Главная страница"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>KvadroView - Thermal Analysis</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
            h1 { color: #2c3e50; }
            .menu { display: flex; gap: 20px; margin: 30px 0; }
            .menu a { padding: 15px 30px; background: #3498db; color: white; text-decoration: none; border-radius: 5px; }
            .menu a:hover { background: #2980b9; }
            .status { padding: 15px; background: #ecf0f1; border-radius: 5px; margin: 20px 0; }
            .data-info { background: #e8f8f5; padding: 15px; border-radius: 5px; margin: 10px 0; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🌡️ KvadroView - Thermal Analysis Interface</h1>
            
            <div class="menu">
                <a href="/load_data">📂 Загрузить данные</a>
                <a href="/view_map">🗺️ Просмотр карты</a>
                <a href="/statistics">📊 Статистика</a>
                <a href="/temporal">⏰ Временной анализ</a>
                <a href="/process">⚙️ Обработать изображения</a>
            </div>
            
            <div class="status">
                <h3>Статус системы</h3>
                <p>✅ Система готова к работе</p>
                <p>📁 Директория: УМПШ new термо</p>
            </div>
            
            <div class="data-info">
                <h3>Быстрый старт</h3>
                <ol>
                    <li>Загрузите данные из директории или обработайте изображения</li>
                    <li>Просмотрите карту с температурными точками</li>
                    <li>Изучите статистику и горячие точки</li>
                </ol>
            </div>
        </div>
    </body>
    </html>
    """


@app.get("/load_data", response_class=HTMLResponse)
async def load_data_page():
    """Страница загрузки данных"""
    import os
    
    # Ищем доступные директории
    current_dir = Path(".")
    available_dirs = []
    for item in current_dir.iterdir():
        if item.is_dir() and not item.name.startswith('.') and not item.name.startswith('__'):
            # Проверяем есть ли в ней JPG файлы
            jpg_count = len(list(item.glob("DJI_*_T.JPG"))) + len(list(item.glob("*.JPG")))
            if jpg_count > 0:
                available_dirs.append((item.name, jpg_count))
    
    dirs_html = ""
    for dir_name, count in available_dirs:
        dirs_html += f'<option value="{dir_name}">{dir_name} ({count} JPG)</option>'
    
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Загрузка данных - KvadroView</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
            .container {{ max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }}
            h1 {{ color: #2c3e50; }}
            .form-group {{ margin: 20px 0; }}
            label {{ display: block; margin-bottom: 5px; font-weight: bold; }}
            input, select {{ width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; box-sizing: border-box; }}
            button {{ padding: 12px 30px; background: #27ae60; color: white; border: none; border-radius: 5px; cursor: pointer; font-size: 16px; }}
            button:hover {{ background: #229954; }}
            .back {{ display: inline-block; margin-bottom: 20px; color: #3498db; text-decoration: none; }}
            .info {{ background: #ecf0f1; padding: 15px; border-radius: 5px; margin: 15px 0; }}
        </style>
    </head>
    <body>
        <div class="container">
            <a href="/" class="back">← Назад</a>
            <h1>📂 Загрузка термальных данных</h1>
            
            <form action="/api/load_from_dir" method="post">
                <h3>Из директории с изображениями</h3>
                
                <div class="form-group">
                    <label>Выберите директорию:</label>
                    <select name="directory" required>
                        {dirs_html if dirs_html else '<option value="УМПШ new термо">УМПШ new термо</option>'}
                    </select>
                </div>
                
                <div class="form-group">
                    <label>Или укажите путь вручную:</label>
                    <input type="text" name="directory_custom" placeholder="Путь к директории с изображениями">
                </div>
                
                <div class="form-group">
                    <label>Кратность выборки (sample_rate):</label>
                    <select name="sample_rate">
                        <option value="5">5 (детально, медленно)</option>
                        <option value="10" selected>10 (баланс)</option>
                        <option value="20">20 (быстро, рекомендуется)</option>
                        <option value="50">50 (очень быстро)</option>
                    </select>
                    <div class="info" style="margin-top: 10px; padding: 10px; font-size: 13px;">
                        <strong>Рекомендуется:</strong> 20 - оптимальный баланс скорости и детализации<br>
                        Чем меньше значение, тем больше точек (медленнее)
                    </div>
                </div>
                
                <button type="submit">🔄 Загрузить данные</button>
            </form>
            
            <hr style="margin: 40px 0;">
            
            <h3>Из ZIP архива с квадрокоптера</h3>
            <div class="info">
                <strong>💡 Подсказка:</strong> Загрузите ZIP архив с термальными изображениями DJI Mavic 3T.
                Система автоматически извлечет и обработает все термальные изображения.
            </div>
            <form action="/api/upload_zip" method="post" enctype="multipart/form-data">
                <div class="form-group">
                    <label>Выберите ZIP файл:</label>
                    <input type="file" name="file" accept=".zip" required>
                </div>
                <div class="form-group">
                    <label>Кратность выборки:</label>
                    <select name="sample_rate">
                        <option value="10" selected>10 (баланс)</option>
                        <option value="20">20 (быстро, рекомендуется)</option>
                        <option value="50">50 (очень быстро)</option>
                    </select>
                </div>
                <button type="submit">📦 Загрузить ZIP</button>
            </form>
            
            <hr style="margin: 40px 0;">
            
            <form action="/api/load_from_csv" method="post">
                <h3>Из CSV файла</h3>
                <div class="form-group">
                    <label>CSV файл:</label>
                    <input type="text" name="csv_file" value="thermal_layers.csv" placeholder="Имя CSV файла">
                </div>
                <button type="submit">Загрузить из CSV</button>
            </form>
        </div>
    </body>
    </html>
    """


@app.post("/api/load_from_dir")
async def load_from_dir(
    directory: str = Form(None), 
    directory_custom: str = Form(None),
    sample_rate: int = Form(20)
):
    """Загружает данные из директории"""
    try:
        # Используем кастомный путь если указан
        dir_path = directory_custom if directory_custom else directory
        
        if not dir_path:
            return JSONResponse({
                "success": False,
                "message": "Укажите директорию"
            }, status_code=400)
        
        success = interface.load_data_from_dir(dir_path, sample_rate)
        if success:
            return JSONResponse({
                "success": True,
                "message": f"Загружено {len(interface.data)} точек",
                "points": len(interface.data),
                "redirect": "/view_map"
            })
        else:
            return JSONResponse({
                "success": False,
                "message": "Не удалось загрузить данные"
            }, status_code=400)
    except Exception as e:
        import traceback
        return JSONResponse({
            "success": False,
            "message": str(e),
            "traceback": traceback.format_exc()
        }, status_code=500)


@app.post("/api/upload_zip")
async def upload_zip(file: UploadFile = File(...), sample_rate: int = Form(10)):
    """Загружает и обрабатывает ZIP архив"""
    try:
        # Сохраняем временный файл
        temp_path = f"temp_{file.filename}"
        
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Обрабатываем ZIP
        processor = ZIPProcessor()
        try:
            df = processor.extract_and_process(temp_path, sample_rate=int(sample_rate))
            
            if len(df) > 0:
                interface.data = df
                
                # Удаляем временный файл
                os.remove(temp_path)
                
                return JSONResponse({
                    "success": True,
                    "message": f"Обработано {len(df)} точек из ZIP архива",
                    "points": len(df),
                    "redirect": "/view_map"
                })
            else:
                return JSONResponse({
                    "success": False,
                    "message": "Не найдено термальных изображений в архиве"
                }, status_code=400)
                
        finally:
            processor.cleanup()
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    except Exception as e:
        import traceback
        return JSONResponse({
            "success": False,
            "message": str(e),
            "traceback": traceback.format_exc()
        }, status_code=500)


@app.get("/temporal", response_class=HTMLResponse)
async def temporal_page():
    """Страница временного анализа"""
    if len(interface.data) == 0:
        return HTMLResponse("""
        <h2>Нет данных</h2>
        <p><a href="/load_data">Загрузить данные</a></p>
        <a href="/">На главную</a>
        """)
    
    # Временная статистика
    from zip_processor import ZIPProcessor
    processor = ZIPProcessor()
    temporal_stats = processor.get_temporal_stats(interface.data)
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Временной анализ - KvadroView</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
            .container {{ max-width: 1000px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }}
            h1 {{ color: #2c3e50; }}
            .stat-box {{ background: #ecf0f1; padding: 20px; margin: 15px 0; border-radius: 5px; }}
            .back {{ display: inline-block; margin-bottom: 20px; color: #3498db; text-decoration: none; }}
            .time-range {{ font-size: 18px; color: #2c3e50; padding: 10px; background: #d5dbdb; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <a href="/" class="back">← Назад</a>
            <h1>⏰ Временной анализ термальных данных</h1>
            
            {f'''<div class="stat-box">
                <h3>Временной период</h3>
                <div class="time-range">
                    <p><strong>Начало съемки:</strong> {temporal_stats.get('start_time', 'N/A')}</p>
                    <p><strong>Окончание съемки:</strong> {temporal_stats.get('end_time', 'N/A')}</p>
                    <p><strong>Длительность:</strong> {temporal_stats.get('duration_minutes', 0):.1f} минут</p>
                    <p><strong>Сессий съемки:</strong> {temporal_stats.get('unique_sessions', 0)}</p>
                </div>
            </div>''' if temporal_stats else ''}
            
            {f'''<div class="stat-box">
                <h3>Температура по часам</h3>
                <div style="margin-top: 15px;">
                    {'<br>'.join([f"Час {hour:02d}:00 - Средняя температура: {temp:.2f}°C" for hour, temp in temporal_stats.get('avg_temp_by_time', {}).items()]) if temporal_stats.get('avg_temp_by_time') else 'Нет данных'}
                </div>
            </div>''' if temporal_stats and temporal_stats.get('avg_temp_by_time') else ''}
            
            {f'''<div class="stat-box">
                <h3>Экстремальные значения</h3>
                <p><strong>Максимальная температура:</strong> {max(interface.data['temperature']):.2f}°C в {temporal_stats.get('max_temp_time', 'N/A')}</p>
                <p><strong>Минимальная температура:</strong> {min(interface.data['temperature']):.2f}°C в {temporal_stats.get('min_temp_time', 'N/A')}</p>
            </div>''' if temporal_stats else ''}
            
            <div style="margin-top: 30px;">
                <a href="/view_map" style="padding: 12px 30px; background: #3498db; color: white; text-decoration: none; border-radius: 5px; margin-right: 10px;">🗺️ Карта</a>
                <a href="/statistics" style="padding: 12px 30px; background: #27ae60; color: white; text-decoration: none; border-radius: 5px;">📊 Статистика</a>
            </div>
        </div>
    </body>
    </html>
    """
    
    return HTMLResponse(html)


@app.get("/view_map")
async def view_map():
    """Создает и показывает карту"""
    try:
        if len(interface.data) == 0:
            return HTMLResponse("""
            <!DOCTYPE html>
            <html><head><title>Нет данных</title></head>
            <body style="font-family: Arial; padding: 40px; text-align: center;">
                <h2>⚠️ Нет данных для отображения</h2>
                <p>Загрузите данные сначала</p>
                <a href="/load_data" style="padding: 10px 20px; background: #3498db; color: white; text-decoration: none; border-radius: 5px; display: inline-block; margin: 10px;">📂 Загрузить данные</a><br>
                <a href="/" style="color: #3498db; text-decoration: none;">На главную</a>
            </body></html>
            """)
        
        # Создаем карту
        map_path = interface.create_map("thermal_map.html")
        
        if map_path and os.path.exists(map_path):
            return FileResponse(map_path, media_type='text/html')
        else:
            return HTMLResponse("""
            <!DOCTYPE html>
            <html><head><title>Ошибка</title></head>
            <body style="font-family: Arial; padding: 40px;">
                <h2>❌ Ошибка создания карты</h2>
                <p>Не удалось создать карту. Проверьте данные.</p>
                <a href="/load_data">Назад</a>
            </body></html>
            """)
            
    except Exception as e:
        import traceback
        return HTMLResponse(f"""
        <!DOCTYPE html>
        <html><head><title>Ошибка</title></head>
        <body style="font-family: Arial; padding: 40px;">
            <h2>❌ Ошибка</h2>
            <pre style="background: #f0f0f0; padding: 15px; border-radius: 5px; overflow: auto;">{str(e)}
{traceback.format_exc()}</pre>
            <a href="/load_data">Назад</a>
        </body></html>
        """)


@app.get("/statistics", response_class=HTMLResponse)
async def statistics_page():
    """Страница статистики"""
    if len(interface.data) == 0:
        return """
        <h2>Нет данных</h2>
        <p><a href="/load_data">Загрузить данные</a></p>
        <a href="/">На главную</a>
        """
    
    stats = interface.get_statistics()
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Статистика - KvadroView</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
            .container {{ max-width: 900px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }}
            h1 {{ color: #2c3e50; }}
            .stat-box {{ background: #ecf0f1; padding: 15px; margin: 10px 0; border-radius: 5px; }}
            .back {{ display: inline-block; margin-bottom: 20px; color: #3498db; text-decoration: none; }}
        </style>
    </head>
    <body>
        <div class="container">
            <a href="/" class="back">← Назад</a>
            <h1>📊 Статистика термальных данных</h1>
            
            <div class="stat-box">
                <h3>Общая информация</h3>
                <p><strong>Всего точек:</strong> {stats.get('total_points', 0):,}</p>
                <p><strong>Уникальных изображений:</strong> {stats.get('unique_images', 0)}</p>
                <p><strong>Точек с GPS:</strong> {stats.get('points_with_gps', 0):,}</p>
            </div>
            
            <div class="stat-box">
                <h3>Температура</h3>
                <p><strong>Минимум:</strong> {stats.get('min_temp', 0):.2f}°C</p>
                <p><strong>Максимум:</strong> {stats.get('max_temp', 0):.2f}°C</p>
                <p><strong>Средняя:</strong> {stats.get('mean_temp', 0):.2f}°C</p>
                <p><strong>Медиана:</strong> {stats.get('median_temp', 0):.2f}°C</p>
                <p><strong>Станд. откл.:</strong> {stats.get('std_temp', 0):.2f}°C</p>
            </div>
            
            <div class="stat-box">
                <h3>Горячие точки</h3>
                <p><strong>Порог (90%):</strong> {stats.get('hot_threshold', 0):.2f}°C</p>
                <p><strong>Горячих точек:</strong> {stats.get('hot_points_count', 0):,}</p>
            </div>
            
            <div style="margin-top: 30px;">
                <a href="/view_map" style="padding: 12px 30px; background: #3498db; color: white; text-decoration: none; border-radius: 5px;">🗺️ Просмотреть карту</a>
            </div>
        </div>
    </body>
    </html>
    """
    
    return HTMLResponse(html)


@app.get("/process", response_class=HTMLResponse)
async def process_page():
    """Страница обработки изображений"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Обработка - KvadroView</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
            .container { max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }
            .back { display: inline-block; margin-bottom: 20px; color: #3498db; text-decoration: none; }
            code { background: #f0f0f0; padding: 2px 6px; border-radius: 3px; }
        </style>
    </head>
    <body>
        <div class="container">
            <a href="/" class="back">← Назад</a>
            <h1>⚙️ Обработка термальных изображений</h1>
            
            <h2>Использование командной строки</h2>
            <p>Для обработки изображений используйте:</p>
            <pre style="background: #f0f0f0; padding: 15px; border-radius: 5px;">
python analyze_thermal_layers.py --dir "УМПШ new термо" --output layers.csv --sample 20</pre>
            
            <p>Или для экспорта в БД:</p>
            <pre style="background: #f0f0f0; padding: 15px; border-radius: 5px;">
python analyze_thermal_layers.py --dir "УМПШ new термо" --output layers.csv --sample 20 --db</pre>
            
            <hr>
            <a href="/">На главную</a>
        </div>
    </body>
    </html>
    """


if __name__ == "__main__":
    import uvicorn
    
    print("="*70)
    print("Запуск KvadroView Web Interface")
    print("="*70)
    print("\nОткройте в браузере: http://localhost:8000")
    print("\nНажмите Ctrl+C для остановки\n")
    
    # Открываем браузер
    try:
        webbrowser.open('http://localhost:8000')
    except:
        pass
    
    uvicorn.run(app, host="0.0.0.0", port=8000)

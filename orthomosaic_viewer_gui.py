"""GUI для просмотра термо ортофотоплана с выделением области и автоматическим разбиением на пласты"""
import folium
from folium.plugins import Draw, MeasureControl
import webbrowser
from pathlib import Path
import json
import sys
import io

from dji_thermal_parser import DJIThermalParser
from thermal_orthomosaic_builder import ThermalOrthomosaicBuilder, read_gps
from thermal_color_calibrator import ThermalColorCalibrator
from gps_cluster_processor import haversine_distance
import numpy as np
from PIL import Image
import rasterio

# Setup UTF-8 encoding
from encoding_utils import setup_utf8_encoding
setup_utf8_encoding()


class OrthomosaicViewerGUI:
    """GUI для просмотра ортофотоплана с выделением области и разбиением на пласты"""
    
    def __init__(self, flight_dir: Path):
        self.flight_dir = flight_dir
        self.parser = DJIThermalParser()
        self.calibrator = ThermalColorCalibrator()
        self.orthomosaic_path = None
        self.map = None
        self.selected_region = None
        
    def build_orthomosaic(self, reference_image_path: Path = None):
        """Создает ортофотоплан из всех фото"""
        print("Building orthomosaic...")
        
        # Используем файл из скриншота для калибровки
        if reference_image_path is None:
            ref_file = self.flight_dir / "DJI_20251103152428_0010_T.JPG"
            if ref_file.exists():
                reference_image_path = ref_file
                print(f"Using reference image: {ref_file.name}")
        
        # Калибруем цвета
        color_mapping = None
        if reference_image_path and reference_image_path.exists():
            reference_temps = {
                'deep_purple': -6.0,  # Из скриншота: Min -6.0°C
                'purple': -5.3,       # Min -5.3°C
                'orange': 16.0,       # Средние значения
                'yellow': 18.5       # Max 18.5°C
            }
            color_mapping = self.calibrator.calibrate_from_reference(
                reference_image_path, reference_temps
            )
            print("Color calibration applied")
        
        # Создаем ортофотоплан
        output_dir = self.flight_dir / 'processed' / 'orthomosaic'
        output_dir.mkdir(parents=True, exist_ok=True)
        self.orthomosaic_path = output_dir / 'thermal_orthomosaic.tif'
        
        builder = ThermalOrthomosaicBuilder(color_mapping=color_mapping)
        result = builder.build_thermal_orthomosaic(
            self.flight_dir, 
            self.orthomosaic_path,
            color_mapping=color_mapping
        )
        
        if result:
            print(f"Orthomosaic saved: {result}")
            return result
        return None
    
    def create_interactive_map(self, output_path: Path = None):
        """Создает интерактивную карту с ортофотопланом и инструментами рисования"""
        
        if output_path is None:
            output_path = self.flight_dir / 'processed' / 'orthomosaic' / 'interactive_map.html'
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Находим центр по GPS координатам фото
        thermal_files = sorted(list(self.flight_dir.glob("*_T.JPG")))
        if not thermal_files:
            print("ERROR: No thermal images found")
            return None
        
        # Получаем GPS координаты
        gps_coords = []
        for f in thermal_files[:10]:  # Берем первые 10 для быстрого расчета центра
            gps = read_gps(f)
            if gps:
                gps_coords.append((gps[0], gps[1]))
        
        if not gps_coords:
            print("ERROR: No GPS coordinates found")
            return None
        
        # Вычисляем центр по GPS координатам (по умолчанию)
        center_lat = np.mean([c[0] for c in gps_coords])
        center_lon = np.mean([c[1] for c in gps_coords])
        
        # Используем центр ортофотоплана если он есть для более точного центрирования
        if self.orthomosaic_path and self.orthomosaic_path.exists():
            try:
                with rasterio.open(self.orthomosaic_path) as src:
                    bounds = src.bounds
                    crs = src.crs
                    if str(crs) != 'EPSG:4326':
                        from rasterio.warp import transform_bounds
                        bounds_wgs84 = transform_bounds(crs, 'EPSG:4326', bounds.left, bounds.bottom, bounds.right, bounds.top)
                        min_lat, min_lon, max_lat, max_lon = bounds_wgs84
                    else:
                        min_lat, min_lon = bounds.bottom, bounds.left
                        max_lat, max_lon = bounds.top, bounds.right
                    
                    # Центр ортофотоплана
                    center_lat = (min_lat + max_lat) / 2
                    center_lon = (min_lon + max_lon) / 2
                    print(f"Using orthomosaic center: ({center_lat:.6f}, {center_lon:.6f})")
            except Exception as e:
                print(f"Using GPS center due to error: {e}")
        
        # Создаем карту с правильным центром
        self.map = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=18,  # Увеличиваем зум для лучшей видимости
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            prefer_canvas=False  # Отключаем canvas для лучшей совместимости
        )
        
        # Добавляем ортофотоплан если существует (как overlay поверх спутника)
        if self.orthomosaic_path and self.orthomosaic_path.exists():
            self._add_orthomosaic_overlay()
        
        # Добавляем инструмент рисования (Draw plugin)
        draw = Draw(
            export=True,
            position='topleft',
            draw_options={
                'polyline': False,
                'rectangle': True,
                'polygon': True,
                'circle': False,
                'marker': False,
                'circlemarker': False,
            },
            edit_options={
                'edit': True,
                'remove': True
            }
        )
        draw.add_to(self.map)
        
        # Добавляем инструмент измерения
        MeasureControl(position='topleft').add_to(self.map)
        
        # Добавляем JavaScript для обработки выделенных областей и разбиения на пласты
        self._add_layer_division_script()
        
        # Добавляем панель управления
        self._add_control_panel()
        
        # Сохраняем карту
        self.map.save(str(output_path))
        print(f"Interactive map saved: {output_path}")
        
        return output_path
    
    def _add_orthomosaic_overlay(self):
        """Добавляет ортофотоплан как overlay на карту"""
        try:
            import base64
            
            with rasterio.open(self.orthomosaic_path) as src:
                bounds = src.bounds
                transform = src.transform
                crs = src.crs
                
                # Преобразуем bounds в WGS84 для folium
                if str(crs) != 'EPSG:4326':
                    from rasterio.warp import transform_bounds
                    bounds_wgs84 = transform_bounds(crs, 'EPSG:4326', bounds.left, bounds.bottom, bounds.right, bounds.top)
                    min_lat, min_lon, max_lat, max_lon = bounds_wgs84
                else:
                    min_lat, min_lon = bounds.bottom, bounds.left
                    max_lat, max_lon = bounds.top, bounds.right
                
                # Создаем PNG из ортофотоплана с даунсемплингом для меньшего размера
                # Читаем с уменьшением для более быстрой загрузки
                scale_factor = 2  # Уменьшаем в 2 раза
                out_height = src.height // scale_factor
                out_width = src.width // scale_factor
                
                data = src.read(
                    [1, 2, 3],
                    out_shape=(3, out_height, out_width),
                    resampling=rasterio.enums.Resampling.bilinear
                )
                data = np.transpose(data, (1, 2, 0))
                
                # Нормализуем данные если нужно
                if data.max() > 255 or data.dtype != np.uint8:
                    data = np.clip(data, 0, 255).astype(np.uint8)
                else:
                    data = data.astype(np.uint8)
                
                # Сохраняем PNG (уменьшенный размер)
                png_path = self.orthomosaic_path.parent / 'thermal_orthomosaic.png'
                Image.fromarray(data).save(png_path, optimize=True, quality=85)
                print(f"PNG saved: {png_path} ({out_width}x{out_height})")
                
                # Читаем PNG и конвертируем в base64 для встраивания в HTML
                with open(png_path, 'rb') as f:
                    png_data = f.read()
                    png_base64 = base64.b64encode(png_data).decode('utf-8')
                
                print(f"Base64 size: {len(png_base64)} chars")
                
                # Используем data URI для встраивания изображения
                image_data_uri = f"data:image/png;base64,{png_base64}"
                
                # Добавляем overlay с base64 изображением (видимый по умолчанию)
                overlay = folium.raster_layers.ImageOverlay(
                    image=image_data_uri,  # Base64 data URI
                    bounds=[[min_lat, min_lon], [max_lat, max_lon]],
                    opacity=0.95,  # Высокая непрозрачность для видимости
                    name='🌡️ Thermal Orthomosaic',
                    interactive=True,
                    zindex=1000,  # Высокий z-index для отображения поверх спутника
                    overlay=True,
                    control=True
                )
                overlay.add_to(self.map)
                
                print(f"Orthomosaic overlay added: bounds=({min_lat:.6f}, {min_lon:.6f}) to ({max_lat:.6f}, {max_lon:.6f})")
                print(f"Overlay visible by default")
        except Exception as e:
            import traceback
            print(f"WARNING: Could not add orthomosaic overlay: {e}")
            print(traceback.format_exc())
    
    def _add_layer_division_script(self):
        """Добавляет JavaScript для автоматического разбиения выделенной области на пласты"""
        
        script = """
        <script>
        var layers = [];
        
        // Обработчик создания фигуры
        map.on('draw:created', function(e) {
            var layer = e.layer;
            var type = e.layerType;
            
            if (type === 'polygon' || type === 'rectangle') {
                // Получаем координаты полигона
                var coords = layer.getLatLngs()[0];
                
                // Вычисляем размеры области
                var bounds = layer.getBounds();
                var ne = bounds.getNorthEast();
                var sw = bounds.getSouthWest();
                
                // Расчет расстояния в метрах (приблизительно)
                function haversine_distance(lat1, lon1, lat2, lon2) {
                    var R = 6371000; // Радиус Земли в метрах
                    var dLat = (lat2 - lat1) * Math.PI / 180;
                    var dLon = (lon2 - lon1) * Math.PI / 180;
                    var a = Math.sin(dLat/2) * Math.sin(dLat/2) +
                            Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
                            Math.sin(dLon/2) * Math.sin(dLon/2);
                    var c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
                    return R * c;
                }
                
                var width_m = haversine_distance(sw.lat, sw.lng, sw.lat, ne.lng);
                var height_m = haversine_distance(sw.lat, sw.lng, ne.lat, sw.lng);
                
                // Разбиваем на пласты с расстоянием 3 метра
                var spacing_m = 3.0;
                var num_layers_width = Math.ceil(width_m / spacing_m);
                var num_layers_height = Math.ceil(height_m / spacing_m);
                
                // Создаем сетку пластов
                var layer_grid = [];
                for (var i = 0; i < num_layers_height; i++) {
                    for (var j = 0; j < num_layers_width; j++) {
                        var lat_start = sw.lat + (ne.lat - sw.lat) * (i / num_layers_height);
                        var lat_end = sw.lat + (ne.lat - sw.lat) * ((i + 1) / num_layers_height);
                        var lon_start = sw.lng + (ne.lng - sw.lng) * (j / num_layers_width);
                        var lon_end = sw.lng + (ne.lng - sw.lng) * ((j + 1) / num_layers_width);
                        
                        var layer_rect = L.rectangle(
                            [[lat_start, lon_start], [lat_end, lon_end]],
                            {color: '#3388ff', fillColor: '#3388ff', fillOpacity: 0.2, weight: 2}
                        );
                        
                        layer_rect.bindPopup(
                            'Layer ' + (i * num_layers_width + j + 1) + '<br>' +
                            'Size: ' + (width_m / num_layers_width).toFixed(1) + 'm x ' + 
                            (height_m / num_layers_height).toFixed(1) + 'm'
                        );
                        
                        layer_grid.push(layer_rect);
                        layer_rect.addTo(map);
                    }
                }
                
                // Сохраняем информацию о выделенной области
                layers.push({
                    original: layer,
                    grid: layer_grid,
                    width_m: width_m,
                    height_m: height_m,
                    num_layers: num_layers_width * num_layers_height
                });
                
                alert('Region divided into ' + (num_layers_width * num_layers_height) + ' layers with 3m spacing');
            }
        });
        
        // Обработчик удаления фигуры
        map.on('draw:deleted', function(e) {
            var layers_to_remove = e.layers;
            layers_to_remove.eachLayer(function(layer) {
                // Удаляем связанные пласты
                for (var i = 0; i < layers.length; i++) {
                    if (layers[i].original === layer) {
                        layers[i].grid.forEach(function(grid_layer) {
                            map.removeLayer(grid_layer);
                        });
                        layers.splice(i, 1);
                        break;
                    }
                }
            });
        });
        </script>
        """
        
        self.map.get_root().html.add_child(folium.Element(script))
    
    def _add_control_panel(self):
        """Добавляет панель управления"""
        panel_html = """
        <div style="position: fixed; top: 10px; right: 10px; width: 300px; 
                    background-color: white; border: 2px solid #ccc; 
                    padding: 15px; z-index: 9999; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.3);">
            <h3 style="margin-top: 0;">Thermal Orthomosaic Viewer</h3>
            <p><strong>Instructions:</strong></p>
            <ol style="font-size: 12px; padding-left: 20px;">
                <li>Use the drawing tools (top-left) to select a region</li>
                <li>Select Rectangle or Polygon tool</li>
                <li>Draw your measurement area</li>
                <li>The area will be automatically divided into layers with 3m spacing</li>
            </ol>
            <hr>
            <p style="font-size: 11px; color: #666;">
                <strong>Measurement spacing:</strong> 3 meters<br>
                <strong>Layers:</strong> Automatic calculation based on area size
            </p>
        </div>
        """
        
        self.map.get_root().html.add_child(folium.Element(panel_html))
        
        # Добавляем LayerControl в конце, чтобы все слои были видны
        folium.LayerControl(position='topright', collapsed=False).add_to(self.map)
    
    def open_map(self, map_path: Path):
        """Открывает карту в браузере через локальный сервер"""
        # Используем веб-сервер для корректного отображения карты
        import threading
        import time
        import os
        
        map_dir = map_path.parent
        
        # Запускаем простой веб-сервер
        try:
            from map_server import CORSRequestHandler
            from http.server import HTTPServer
            
            # Меняем рабочую директорию на папку с картой
            original_dir = os.getcwd()
            os.chdir(str(map_dir))
            
            def run_server():
                server = HTTPServer(('', 8000), CORSRequestHandler)
                print(f"Web server started on http://localhost:8000")
                server.serve_forever()
            
            server_thread = threading.Thread(target=run_server, daemon=True)
            server_thread.start()
            
            time.sleep(1.5)  # Даем серверу время запуститься
            url = 'http://localhost:8000/interactive_map.html'
            print(f"Opening map: {url}")
            webbrowser.open(url)
            
            # Возвращаем рабочую директорию
            os.chdir(original_dir)
            
        except Exception as e:
            print(f"Could not start server: {e}")
            print("Opening file directly (may not display correctly)")
            webbrowser.open(str(map_path.absolute()))


def main():
    """Главная функция"""
    flight_dir = Path("DCIM/DJI_202511031507_003_LiveMissionRec")
    
    if not flight_dir.exists():
        print(f"ERROR: Flight directory not found: {flight_dir}")
        return
    
    print("="*70)
    print("Thermal Orthomosaic Viewer - Region Selection and Layer Division")
    print("="*70)
    
    # Создаем viewer
    viewer = OrthomosaicViewerGUI(flight_dir)
    
    # Создаем ортофотоплан
    print("\n1. Building orthomosaic...")
    ref_image = flight_dir / "DJI_20251103152428_0010_T.JPG"
    ortho_path = viewer.build_orthomosaic(ref_image if ref_image.exists() else None)
    
    if not ortho_path:
        print("WARNING: Could not build orthomosaic, continuing with map anyway...")
    
    # Создаем интерактивную карту
    print("\n2. Creating interactive map...")
    map_path = viewer.create_interactive_map()
    
    if map_path:
        print(f"\n✓ Map created successfully!")
        print(f"  Path: {map_path}")
        print("\nOpening map in browser...")
        viewer.open_map(map_path)
    else:
        print("ERROR: Could not create map")


if __name__ == "__main__":
    main()


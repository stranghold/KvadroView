"""
Создание карты с ортофотопланом с дрона в качестве подложки
и наложенным термослоем
"""

import folium
from folium.plugins import HeatMap
import pandas as pd
from pathlib import Path
import rasterio


def create_thermal_map_with_drone_basemap():
    """Создает карту с ортофотопланом с дрона"""
    
    # Загружаем данные
    df = pd.read_csv('thermal_layers.csv')
    gps_data = df[df['latitude'].notna() & df['longitude'].notna()]
    
    center_lat = gps_data['latitude'].mean()
    center_lon = gps_data['longitude'].mean()
    
    print(f"Creating map with {len(gps_data)} points")
    print(f"Center: {center_lat:.6f}, {center_lon:.6f}")
    
    # Создаем карту
    m = folium.Map(location=[center_lat, center_lon], zoom_start=15)
    
    # Ищем ортофотоплан Metashape
    orthomosaics = list(Path(".").glob("**/*tile-0-0.tif"))
    
    if orthomosaics:
        ortho_path = orthomosaics[0]
        print(f"Found orthomosaic: {ortho_path}")
        
        try:
            # Читаем bounds из GeoTIFF
            with rasterio.open(ortho_path) as src:
                bounds = src.bounds
                
                # Добавляем как ImageOverlay
                folium.raster_layers.ImageOverlay(
                    image=str(ortho_path),
                    bounds=[
                        [bounds.bottom, bounds.left],
                        [bounds.top, bounds.right]
                    ],
                    opacity=0.6,
                    name='Ортофотоплан с дрона (Metashape)',
                    overlay=False,
                    control=True
                ).add_to(m)
                
                print("✓ Added orthomosaic overlay")
        except Exception as e:
            print(f"Error adding orthomosaic: {e}")
    
    # Добавляем стандартную спутниковую подложку
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Esri',
        name='Satellite View',
        overlay=False,
        control=True
    ).add_to(m)
    
    folium.TileLayer('OpenStreetMap', name='OpenStreetMap').add_to(m)
    
    # Группируем данные для HeatMap
    sample_data = gps_data.sample(min(10000, len(gps_data))) if len(gps_data) > 10000 else gps_data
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
    }, name='Температурная карта', overlay=True).add_to(m)
    
    # Добавляем маркеры
    marker_cluster = folium.plugins.MarkerCluster(name='Детали')
    
    unique_points = sample_data.groupby(['lat_rounded', 'lon_rounded']).agg({
        'temperature': ['min', 'max', 'mean'],
    }).reset_index()
    unique_points.columns = ['lat_rounded', 'lon_rounded', 'temp_min', 'temp_max', 'temp_mean']
    
    for idx, row in unique_points.head(300).iterrows():
        folium.Marker(
            location=[row['lat_rounded'], row['lon_rounded']],
            popup=folium.Popup(
                f"🌡️ Средняя: {row['temp_mean']:.1f}°C<br>🔥 Макс: {row['temp_max']:.1f}°C<br>❄️ Мин: {row['temp_min']:.1f}°C",
                max_width=200
            ),
            tooltip=f"{row['temp_mean']:.1f}°C"
        ).add_to(marker_cluster)
    
    marker_cluster.add_to(m)
    
    # Добавляем контрол слоев
    folium.LayerControl(collapsed=False).add_to(m)
    
    # Сохраняем
    output_path = "thermal_map_with_drone.html"
    m.save(output_path)
    print(f"\n✓ Map saved to {output_path}")
    print(f"\n📊 Слои для переключения:")
    print(f"  1. Ортофотоплан с дрона - ПОДЛОЖКА с реальными фото")
    print(f"  2. Satellite View - спутниковая подложка")
    print(f"  3. OpenStreetMap - карта улиц")
    print(f"  4. Температурная карта - HeatMap поверх")
    print(f"  5. Детали - маркеры с температурами")


if __name__ == "__main__":
    create_thermal_map_with_drone_basemap()










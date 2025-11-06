"""Быстрый просмотр образца данных"""
import pandas as pd
import folium
from folium.plugins import HeatMap
from pathlib import Path

# Загружаем детальные данные
df = pd.read_csv("thermal_layers_detailed.csv")
print(f"Всего точек: {len(df):,}")

# Берем небольшой сэмпл для быстрой визуализации
sample = df.sample(min(5000, len(df)))

gps_sample = sample[sample['latitude'].notna() & sample['longitude'].notna()]
print(f"С GPS: {len(gps_sample):,}")

if len(gps_sample) > 0:
    center_lat, center_lon = gps_sample['latitude'].mean(), gps_sample['longitude'].mean()
    
    m = folium.Map(location=[center_lat, center_lon], zoom_start=17)
    
    # Добавляем спутниковую подложку
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Esri',
        name='Satellite',
        overlay=False,
        control=True
    ).add_to(m)
    
    # HeatMap с РЕАЛЬНЫМИ данными БЕЗ blur
    heat_data = [[row['latitude'], row['longitude'], row['temperature']] 
                  for _, row in gps_sample.iterrows()]
    
    HeatMap(heat_data, radius=20, blur=5, max_zoom=1).add_to(m)
    
    # Добавляем маркеры с точными значениями
    marker_cluster = folium.plugins.MarkerCluster(name='Точки измерений')
    
    for idx, row in gps_sample.head(200).iterrows():
        html_popup = f"""
        <div style="font-family: Arial; padding: 5px;">
            <p style="margin: 0; font-weight: bold; color: #e74c3c;">🌡️ {row['temperature']:.1f}°C</p>
            <p style="margin: 5px 0 0 0; font-size: 11px;">📍 {row['latitude']:.6f}, {row['longitude']:.6f}</p>
        </div>
        """
        
        # Цвет маркера по температуре
        if row['temperature'] < 0:
            color = 'blue'
        elif row['temperature'] < 20:
            color = 'green'
        elif row['temperature'] < 40:
            color = 'yellow'
        elif row['temperature'] < 60:
            color = 'orange'
        else:
            color = 'red'
        
        marker_cluster.add_child(
            folium.Marker(
                [row['latitude'], row['longitude']],
                popup=folium.Popup(html_popup, max_width=200),
                icon=folium.Icon(color=color, icon='info-sign', prefix='glyphicon')
            )
        )
    
    marker_cluster.add_to(m)
    
    folium.LayerControl().add_to(m)
    
    output = "map_detailed.html"
    m.save(output)
    print(f"\n[OK] Карта сохранена: {output}")
    print(f"Откройте в браузере: file:///{Path(output).absolute()}")
else:
    print("Нет GPS данных для визуализации")










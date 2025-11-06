#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Интерактивная карта с Folium - с РЕАЛЬНЫМ ортофотопланом и hover tooltips
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pandas as pd
import numpy as np
from pathlib import Path
import folium
from folium import plugins
import json
import rasterio
from rasterio.warp import transform_bounds
from PIL import Image

class FoliumInteractiveMap:
    """Интерактивная карта с ортофотопланом и tooltips"""
    
    def __init__(self, csv_path: str = "thermal_layers.csv"):
        self.csv_path = csv_path
        self.data = None
        self.ortho_info = None
        
    def load_data(self, max_points: int = 50000):
        """Загрузка данных с равномерным семплированием"""
        print(f"⏳ Загрузка данных (max {max_points:,} точек)...")
        
        # Читаем с семплированием
        total_lines = sum(1 for _ in open(self.csv_path, 'r', encoding='utf-8')) - 1
        skip_rate = max(1, total_lines // max_points)
        
        self.data = pd.read_csv(
            self.csv_path,
            skiprows=lambda i: i > 0 and i % skip_rate != 0
        )
        
        # Фильтруем валидные данные
        self.data = self.data[
            self.data['latitude'].notna() & 
            self.data['longitude'].notna() &
            self.data['temperature'].notna() &
            (self.data['temperature'] >= -50) &  # фильтр аномалий
            (self.data['temperature'] <= 200)
        ]
        
        print(f"✓ Загружено {len(self.data):,} точек")
        print(f"📊 Температуры: {self.data['temperature'].min():.1f}°C - {self.data['temperature'].max():.1f}°C")
        return self.data
    
    def load_orthomosaic_info(self):
        """Загрузка информации об ортофотоплане"""
        ortho_json = Path("orthomosaic_tiles_fixed.json")
        if ortho_json.exists():
            with open(ortho_json, 'r', encoding='utf-8') as f:
                tiles = json.load(f)
                if tiles:
                    # Берем самый большой
                    self.ortho_info = max(tiles, key=lambda x: x['width'] * x['height'])
                    print(f"✓ Найден ортофотоплан: {Path(self.ortho_info['path']).name}")
                    return True
        return False
    
    def get_color_for_temp(self, temp: float, min_temp: float, max_temp: float) -> str:
        """Получить цвет для температуры (градиент синий→зеленый→желтый→красный)"""
        # Нормализуем температуру в диапазон 0-1
        normalized = (temp - min_temp) / (max_temp - min_temp) if max_temp > min_temp else 0.5
        
        # Jet colormap approximation
        if normalized < 0.25:
            # синий → голубой
            r = 0
            g = int(normalized * 4 * 255)
            b = 255
        elif normalized < 0.5:
            # голубой → зеленый
            r = 0
            g = 255
            b = int((0.5 - normalized) * 4 * 255)
        elif normalized < 0.75:
            # зеленый → желтый → оранжевый
            r = int((normalized - 0.5) * 4 * 255)
            g = 255
            b = 0
        else:
            # оранжевый → красный
            r = 255
            g = int((1 - normalized) * 4 * 255)
            b = 0
        
        return f'#{r:02x}{g:02x}{b:02x}'
    
    def create_map(self, output_path: str = "folium_interactive_map.html"):
        """Создание интерактивной карты"""
        
        if self.data is None:
            self.load_data()
        
        self.load_orthomosaic_info()
        
        # Центр карты
        center_lat = self.data['latitude'].mean()
        center_lon = self.data['longitude'].mean()
        
        # Создаем базовую карту
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=16,
            tiles=None
        )
        
        # 1. Добавляем satellite imagery как базовый слой
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='Satellite',
            overlay=False,
            control=True
        ).add_to(m)
        
        # 2. Добавляем ортофотоплан как ImageOverlay
        if self.ortho_info:
            try:
                ortho_path = Path(self.ortho_info['path'])
                if ortho_path.exists():
                    print(f"⏳ Добавление ортофотоплана...")
                    
                    bounds = self.ortho_info['bounds']
                    
                    # Создаем временный PNG для Folium
                    temp_png = "temp_ortho.png"
                    
                    with rasterio.open(ortho_path) as src:
                        # Читаем изображение с даунсемплингом для производительности
                        data = src.read(
                            out_shape=(
                                src.count,
                                int(src.height / 4),
                                int(src.width / 4)
                            ),
                            resampling=rasterio.enums.Resampling.bilinear
                        )
                        
                        # Конвертируем в RGB
                        if data.shape[0] >= 3:
                            img_data = np.dstack([data[i] for i in range(3)])
                        else:
                            img_data = np.dstack([data[0]] * 3)
                        
                        # Нормализуем
                        img_data = ((img_data - img_data.min()) / 
                                   (img_data.max() - img_data.min()) * 255).astype(np.uint8)
                        
                        # Сохраняем как PNG
                        Image.fromarray(img_data).save(temp_png)
                    
                    # Добавляем на карту
                    folium.raster_layers.ImageOverlay(
                        image=temp_png,
                        bounds=[
                            [bounds['south'], bounds['west']],
                            [bounds['north'], bounds['east']]
                        ],
                        opacity=0.8,
                        name='Ортофотоплан',
                        interactive=True,
                        cross_origin=False,
                        zindex=1
                    ).add_to(m)
                    
                    print(f"✓ Ортофотоплан добавлен")
            except Exception as e:
                print(f"⚠️ Ошибка добавления ортофотоплана: {e}")
        
        # 3. Добавляем температурные точки с интерактивными маркерами
        print(f"⏳ Добавление {len(self.data):,} точек...")
        
        min_temp = self.data['temperature'].min()
        max_temp = self.data['temperature'].max()
        
        # Группируем точки для MarkerCluster
        marker_cluster = plugins.MarkerCluster(
            name='Точки измерений',
            overlay=True,
            control=True,
            show=False  # Скрыты по умолчанию
        )
        
        # Добавляем выборку точек с детальными popup
        sample_data = self.data.sample(min(1000, len(self.data)))
        
        for _, row in sample_data.iterrows():
            color = self.get_color_for_temp(row['temperature'], min_temp, max_temp)
            
            folium.CircleMarker(
                location=[row['latitude'], row['longitude']],
                radius=5,
                popup=folium.Popup(
                    f"""
                    <div style='width: 250px;'>
                        <h4 style='margin:0;'>🌡️ {row['temperature']:.1f}°C</h4>
                        <hr style='margin:5px 0;'>
                        <b>📍 Координаты:</b><br>
                        Широта: {row['latitude']:.6f}°<br>
                        Долгота: {row['longitude']:.6f}°<br>
                        <hr style='margin:5px 0;'>
                        <b>📁 Файл:</b><br>
                        {Path(row['filename']).name}
                    </div>
                    """,
                    max_width=300
                ),
                tooltip=f"🌡️ {row['temperature']:.1f}°C",
                color=color,
                fill=True,
                fillColor=color,
                fillOpacity=0.7,
                weight=1
            ).add_to(marker_cluster)
        
        marker_cluster.add_to(m)
        
        # 4. Добавляем HeatMap с температурами
        print("⏳ Создание тепловой карты...")
        
        heat_data = [
            [row['latitude'], row['longitude'], row['temperature']]
            for _, row in self.data.iterrows()
        ]
        
        plugins.HeatMap(
            heat_data,
            name='Тепловая карта',
            min_opacity=0.3,
            max_opacity=0.8,
            radius=15,
            blur=20,
            gradient={
                0.0: 'blue',
                0.25: 'cyan',
                0.5: 'lime',
                0.75: 'yellow',
                1.0: 'red'
            },
            overlay=True,
            control=True,
            show=True
        ).add_to(m)
        
        # 5. Добавляем горячие точки (>60°C)
        hot_threshold = 60
        hot_points = self.data[self.data['temperature'] > hot_threshold]
        
        if len(hot_points) > 0:
            print(f"⏳ Добавление {len(hot_points):,} горячих точек (>{hot_threshold}°C)...")
            
            hot_group = folium.FeatureGroup(name=f'🔥 Горячие точки (>{hot_threshold}°C)', show=True)
            
            hot_sample = hot_points.sample(min(500, len(hot_points)))
            
            for _, row in hot_sample.iterrows():
                folium.CircleMarker(
                    location=[row['latitude'], row['longitude']],
                    radius=8,
                    popup=f"⚠️ ГОРЯЧАЯ ТОЧКА<br><b>{row['temperature']:.1f}°C</b>",
                    tooltip=f"🔥 {row['temperature']:.1f}°C",
                    color='darkred',
                    fill=True,
                    fillColor='red',
                    fillOpacity=0.9,
                    weight=2
                ).add_to(hot_group)
            
            hot_group.add_to(m)
        
        # 6. Добавляем контролы
        folium.LayerControl(position='topright', collapsed=False).add_to(m)
        
        # 7. Добавляем легенду
        legend_html = f"""
        <div style="position: fixed; 
                    bottom: 50px; right: 50px; 
                    width: 200px; height: auto;
                    background-color: white;
                    border: 2px solid grey;
                    border-radius: 5px;
                    padding: 10px;
                    font-size: 14px;
                    z-index: 9999;
                    box-shadow: 2px 2px 6px rgba(0,0,0,0.3);">
            <h4 style="margin: 0 0 10px 0;">🌡️ Температура</h4>
            <div style="background: linear-gradient(to top, blue, cyan, lime, yellow, red);
                        height: 150px; width: 30px; float: left; margin-right: 10px;"></div>
            <div style="float: left;">
                <p style="margin: 0; line-height: 1.5;">
                    <b>{max_temp:.1f}°C</b><br><br><br><br>
                    <b>{(min_temp+max_temp)/2:.1f}°C</b><br><br><br><br>
                    <b>{min_temp:.1f}°C</b>
                </p>
            </div>
            <div style="clear: both;"></div>
            <hr style="margin: 10px 0;">
            <p style="margin: 0; font-size: 12px;">
                📊 Точек: {len(self.data):,}<br>
                🔥 Горячих: {len(hot_points):,}
            </p>
        </div>
        """
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # Сохраняем
        m.save(output_path)
        
        print(f"\n✅ Карта сохранена: {output_path}")
        print(f"📊 Статистика:")
        print(f"  • Всего точек: {len(self.data):,}")
        print(f"  • Температуры: {min_temp:.1f}°C - {max_temp:.1f}°C")
        print(f"  • Горячих точек (>{hot_threshold}°C): {len(hot_points):,}")
        
        return output_path


def create_folium_map():
    """Создание Folium карты с ортофотопланом"""
    
    print("="*70)
    print("🗺️  Создание интерактивной Folium карты с ортофотопланом")
    print("="*70)
    
    mapper = FoliumInteractiveMap()
    output = mapper.create_map()
    
    print("\n" + "="*70)
    print("✅ ГОТОВО!")
    print("="*70)
    print(f"\n🌐 Откройте файл: {output}")
    print("\n💡 Возможности:")
    print("  ✅ Ортофотоплан как подложка")
    print("  ✅ Hover tooltips на точках")
    print("  ✅ Детальные popup с информацией")
    print("  ✅ Тепловая карта")
    print("  ✅ Горячие точки")
    print("  ✅ Переключение слоев")
    print("  ✅ Зум и навигация")
    

if __name__ == "__main__":
    create_folium_map()










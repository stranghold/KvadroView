#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
УЛУЧШЕННАЯ интерактивная карта - яркая, информативная, красивая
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
from PIL import Image

class EnhancedThermalMap:
    """Улучшенная карта с ярким ортофотопланом и детальной визуализацией"""
    
    def __init__(self, csv_path: str = "thermal_layers.csv"):
        self.csv_path = csv_path
        self.data = None
        self.ortho_info = None
        
    def load_data(self, max_points: int = 30000):
        """Загрузка данных"""
        print(f"⏳ Загрузка данных (max {max_points:,} точек)...")
        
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
            (self.data['temperature'] >= 0) &  # только положительные
            (self.data['temperature'] <= 150)   # реальный диапазон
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
                    self.ortho_info = max(tiles, key=lambda x: x['width'] * x['height'])
                    print(f"✓ Найден ортофотоплан: {Path(self.ortho_info['path']).name}")
                    return True
        return False
    
    def create_enhanced_map(self, output_path: str = "enhanced_thermal_map.html"):
        """Создание улучшенной карты"""
        
        if self.data is None:
            self.load_data()
        
        self.load_orthomosaic_info()
        
        # Центр карты
        center_lat = self.data['latitude'].mean()
        center_lon = self.data['longitude'].mean()
        
        # Создаем базовую карту с темной темой
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=17,  # Ближе
            tiles=None,
            prefer_canvas=True
        )
        
        # 1. БАЗОВЫЙ СЛОЙ - Satellite (всегда внизу)
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='🛰️ Спутник',
            overlay=False,
            control=True,
            show=True
        ).add_to(m)
        
        # 2. ОРТОФОТОПЛАН - ЯРКИЙ и ЧЕТКИЙ (100% непрозрачность)
        if self.ortho_info:
            try:
                ortho_path = Path(self.ortho_info['path'])
                if ortho_path.exists():
                    print(f"⏳ Обработка ортофотоплана...")
                    
                    bounds = self.ortho_info['bounds']
                    temp_png = "enhanced_ortho.png"
                    
                    with rasterio.open(ortho_path) as src:
                        # Читаем с меньшим даунсемплингом для лучшего качества
                        scale = 2  # Вместо 4
                        data = src.read(
                            out_shape=(
                                src.count,
                                int(src.height / scale),
                                int(src.width / scale)
                            ),
                            resampling=rasterio.enums.Resampling.lanczos
                        )
                        
                        # Конвертируем в RGB с улучшенной контрастностью
                        if data.shape[0] >= 3:
                            img_data = np.dstack([data[i] for i in range(3)])
                        else:
                            img_data = np.dstack([data[0]] * 3)
                        
                        # Улучшаем контраст (растягиваем гистограмму)
                        for i in range(3):
                            channel = img_data[:,:,i]
                            p2, p98 = np.percentile(channel, (2, 98))
                            channel = np.clip((channel - p2) / (p98 - p2) * 255, 0, 255)
                            img_data[:,:,i] = channel
                        
                        img_data = img_data.astype(np.uint8)
                        
                        # Сохраняем с максимальным качеством
                        Image.fromarray(img_data).save(temp_png, quality=95, optimize=True)
                    
                    # Добавляем на карту с ПОЛНОЙ непрозрачностью
                    folium.raster_layers.ImageOverlay(
                        image=temp_png,
                        bounds=[
                            [bounds['south'], bounds['west']],
                            [bounds['north'], bounds['east']]
                        ],
                        opacity=1.0,  # ПОЛНАЯ непрозрачность
                        name='📸 Ортофотоплан (DRONE)',
                        interactive=True,
                        cross_origin=False,
                        zindex=1
                    ).add_to(m)
                    
                    print(f"✓ Ортофотоплан добавлен (100% яркость)")
            except Exception as e:
                print(f"⚠️ Ошибка: {e}")
        
        # 3. ТЕМПЕРАТУРНЫЕ ЗОНЫ - цветные полигоны по диапазонам
        print("⏳ Создание температурных зон...")
        
        min_temp = self.data['temperature'].min()
        max_temp = self.data['temperature'].max()
        
        # Разбиваем на 5 температурных зон
        temp_zones = [
            (min_temp, 30, 'blue', '❄️ Холодная зона', 0.3),
            (30, 50, 'cyan', '🌊 Прохладная зона', 0.4),
            (50, 70, 'lime', '🌿 Теплая зона', 0.5),
            (70, 90, 'yellow', '☀️ Горячая зона', 0.6),
            (90, max_temp, 'red', '🔥 Критическая зона', 0.7)
        ]
        
        for t_min, t_max, color, label, opacity in temp_zones:
            zone_data = self.data[
                (self.data['temperature'] >= t_min) & 
                (self.data['temperature'] < t_max)
            ]
            
            if len(zone_data) > 0:
                zone_group = folium.FeatureGroup(name=label, show=True)
                
                # Берем каждую 10-ю точку для производительности
                sample = zone_data.iloc[::10]
                
                for _, row in sample.iterrows():
                    folium.CircleMarker(
                        location=[row['latitude'], row['longitude']],
                        radius=6,
                        color=color,
                        fill=True,
                        fillColor=color,
                        fillOpacity=opacity,
                        weight=1,
                        popup=f"<b>{row['temperature']:.1f}°C</b><br>{label}",
                        tooltip=f"{row['temperature']:.1f}°C"
                    ).add_to(zone_group)
                
                zone_group.add_to(m)
        
        # 4. ГОРЯЧИЕ ТОЧКИ - КРУПНЫЕ ЯРКИЕ МАРКЕРЫ
        hot_threshold = 70
        hot_points = self.data[self.data['temperature'] > hot_threshold]
        
        if len(hot_points) > 0:
            print(f"⏳ Добавление {len(hot_points):,} горячих точек (>{hot_threshold}°C)...")
            
            hot_group = folium.FeatureGroup(name=f'🔥 ГОРЯЧИЕ ТОЧКИ (>{hot_threshold}°C)', show=True)
            
            for _, row in hot_points.iterrows():
                # Размер маркера зависит от температуры
                size = 10 + (row['temperature'] - hot_threshold) / 5
                
                folium.CircleMarker(
                    location=[row['latitude'], row['longitude']],
                    radius=size,
                    popup=folium.Popup(
                        f"""
                        <div style='width: 200px; text-align: center;'>
                            <h3 style='color: red; margin: 5px;'>🔥 ГОРЯЧАЯ ТОЧКА</h3>
                            <h2 style='color: darkred; margin: 10px;'>{row['temperature']:.1f}°C</h2>
                            <hr>
                            <p><b>📍 GPS:</b><br>
                            {row['latitude']:.6f}°<br>
                            {row['longitude']:.6f}°</p>
                            <p><b>📁 Файл:</b><br>
                            {Path(row['filename']).name}</p>
                        </div>
                        """,
                        max_width=250
                    ),
                    tooltip=f"🔥 {row['temperature']:.1f}°C - ГОРЯЧО!",
                    color='darkred',
                    fill=True,
                    fillColor='red',
                    fillOpacity=0.9,
                    weight=3
                ).add_to(hot_group)
            
            hot_group.add_to(m)
        
        # 5. ТЕПЛОВАЯ КАРТА (можно включить/отключить)
        print("⏳ Создание тепловой карты...")
        
        heat_data = [
            [row['latitude'], row['longitude'], row['temperature']]
            for _, row in self.data.iterrows()
        ]
        
        plugins.HeatMap(
            heat_data,
            name='🌡️ Тепловая карта',
            min_opacity=0.2,
            max_opacity=0.6,
            radius=20,
            blur=25,
            gradient={
                0.0: 'blue',
                0.2: 'cyan',
                0.4: 'lime',
                0.6: 'yellow',
                0.8: 'orange',
                1.0: 'red'
            },
            overlay=True,
            control=True,
            show=False  # Выключена по умолчанию
        ).add_to(m)
        
        # 6. Контролы и плагины
        folium.LayerControl(position='topright', collapsed=False).add_to(m)
        
        # MiniMap для ориентации
        minimap = plugins.MiniMap(toggle_display=True)
        m.add_child(minimap)
        
        # Fullscreen
        plugins.Fullscreen(
            position='topleft',
            title='Полноэкранный режим',
            title_cancel='Выход',
            force_separate_button=True
        ).add_to(m)
        
        # Measure tool
        plugins.MeasureControl(
            position='topleft',
            primary_length_unit='meters',
            secondary_length_unit='kilometers',
            primary_area_unit='sqmeters'
        ).add_to(m)
        
        # 7. УЛУЧШЕННАЯ ЛЕГЕНДА
        legend_html = f"""
        <div style="position: fixed; 
                    bottom: 30px; right: 30px; 
                    width: 280px; height: auto;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    border: 3px solid white;
                    border-radius: 15px;
                    padding: 20px;
                    font-family: Arial, sans-serif;
                    font-size: 14px;
                    z-index: 9999;
                    box-shadow: 0 10px 30px rgba(0,0,0,0.5);
                    color: white;">
            <h3 style="margin: 0 0 15px 0; text-align: center; color: white;">
                🌡️ ТЕМПЕРАТУРНАЯ ШКАЛА
            </h3>
            
            <div style="background: linear-gradient(to top, 
                        blue 0%, cyan 20%, lime 40%, yellow 60%, orange 80%, red 100%);
                        height: 200px; width: 40px; float: left; 
                        margin-right: 15px; border-radius: 5px;
                        border: 2px solid white;"></div>
            
            <div style="float: left; color: white; font-weight: bold; line-height: 2.5;">
                <p style="margin: 5px 0;">{max_temp:.1f}°C 🔥</p>
                <p style="margin: 30px 0;">{(max_temp*0.75 + min_temp*0.25):.1f}°C</p>
                <p style="margin: 30px 0;">{(max_temp + min_temp)/2:.1f}°C</p>
                <p style="margin: 30px 0;">{(max_temp*0.25 + min_temp*0.75):.1f}°C</p>
                <p style="margin: 5px 0;">{min_temp:.1f}°C ❄️</p>
            </div>
            
            <div style="clear: both;"></div>
            
            <hr style="margin: 15px 0; border: 1px solid rgba(255,255,255,0.3);">
            
            <div style="text-align: center; color: white;">
                <p style="margin: 5px 0;"><b>📊 Всего точек:</b> {len(self.data):,}</p>
                <p style="margin: 5px 0;"><b>🔥 Горячих:</b> {len(hot_points):,}</p>
                <p style="margin: 5px 0;"><b>📏 Средняя:</b> {self.data['temperature'].mean():.1f}°C</p>
            </div>
            
            <div style="margin-top: 15px; padding: 10px; 
                        background: rgba(255,255,255,0.2); 
                        border-radius: 8px; text-align: center;">
                <small style="color: white;">
                    💡 Кликайте на точки<br>
                    🖱️ Используйте инструменты слева
                </small>
            </div>
        </div>
        """
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # 8. Заголовок с инструкциями
        title_html = f"""
        <div style="position: fixed; 
                    top: 10px; left: 50%; transform: translateX(-50%);
                    width: 600px;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    border: 3px solid white;
                    border-radius: 15px;
                    padding: 15px;
                    text-align: center;
                    z-index: 9999;
                    box-shadow: 0 10px 30px rgba(0,0,0,0.5);
                    color: white;
                    font-family: Arial, sans-serif;">
            <h2 style="margin: 0 0 10px 0; color: white;">
                🚁 KvadroView - Тепловая карта DJI Mavic 3T
            </h2>
            <p style="margin: 5px 0; font-size: 14px;">
                📸 <b>Ортофотоплан</b> | 
                🌡️ <b>Температуры: {min_temp:.1f}°C - {max_temp:.1f}°C</b> | 
                🔥 <b>Горячих точек: {len(hot_points):,}</b>
            </p>
        </div>
        """
        m.get_root().html.add_child(folium.Element(title_html))
        
        # Сохраняем
        m.save(output_path)
        
        print(f"\n✅ Улучшенная карта сохранена: {output_path}")
        print(f"📊 Статистика:")
        print(f"  • Всего точек: {len(self.data):,}")
        print(f"  • Температуры: {min_temp:.1f}°C - {max_temp:.1f}°C")
        print(f"  • Средняя: {self.data['temperature'].mean():.1f}°C")
        print(f"  • Горячих точек (>{hot_threshold}°C): {len(hot_points):,}")
        
        return output_path


def create_map():
    """Создание улучшенной карты"""
    
    print("="*70)
    print("🎨 Создание УЛУЧШЕННОЙ интерактивной карты")
    print("="*70)
    
    mapper = EnhancedThermalMap()
    output = mapper.create_enhanced_map()
    
    print("\n" + "="*70)
    print("✅ ГОТОВО!")
    print("="*70)
    print(f"\n🌐 Откройте: {output}")
    print("\n✨ НОВЫЕ ВОЗМОЖНОСТИ:")
    print("  ✅ Яркий ортофотоплан (100% непрозрачность)")
    print("  ✅ 5 цветовых температурных зон")
    print("  ✅ Крупные красные маркеры горячих точек")
    print("  ✅ MiniMap для ориентации")
    print("  ✅ Fullscreen режим")
    print("  ✅ Измерительный инструмент")
    print("  ✅ Красивые градиентные легенды")
    print("  ✅ Детальные popup с информацией")
    

if __name__ == "__main__":
    create_map()










#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ТОЧНАЯ КОПИЯ стиля DJI - цветные маркеры поверх ортофотоплана
Без размытого градиента - только четкие маркеры!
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

class DJIStyleMap:
    """Карта в стиле DJI - четкие цветные маркеры"""
    
    def __init__(self, csv_path: str = "thermal_layers.csv"):
        self.csv_path = csv_path
        self.data = None
        self.ortho_info = None
        
    def load_data(self, sample_every: int = 20):
        """Загрузка данных - берем МНОГО точек для детализации"""
        print(f"⏳ Загрузка данных (каждая {sample_every}-я точка)...")
        
        self.data = pd.read_csv(
            self.csv_path,
            skiprows=lambda i: i > 0 and i % sample_every != 0
        )
        
        # Фильтруем валидные данные
        self.data = self.data[
            self.data['latitude'].notna() & 
            self.data['longitude'].notna() &
            self.data['temperature'].notna() &
            (self.data['temperature'] >= -50) &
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
                    self.ortho_info = max(tiles, key=lambda x: x['width'] * x['height'])
                    print(f"✓ Найден ортофотоплан: {Path(self.ortho_info['path']).name}")
                    return True
        return False
    
    def get_marker_color(self, temp: float, min_temp: float, max_temp: float) -> str:
        """Получить цвет маркера по температуре (как на скриншоте)"""
        # Нормализуем температуру
        if max_temp > min_temp:
            norm = (temp - min_temp) / (max_temp - min_temp)
        else:
            norm = 0.5
        
        # Определяем цвет как на скриншоте
        if norm < 0.33:
            return 'blue'  # Холодные
        elif norm < 0.66:
            return 'lightblue'  # Прохладные
        elif norm < 0.85:
            return 'orange'  # Теплые
        else:
            return 'red'  # Горячие
    
    def create_dji_map(self, output_path: str = "dji_style_map.html"):
        """Создание карты в стиле DJI"""
        
        if self.data is None:
            self.load_data()
        
        self.load_orthomosaic_info()
        
        # Центр карты
        center_lat = self.data['latitude'].mean()
        center_lon = self.data['longitude'].mean()
        
        # Создаем базовую карту
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=18,
            tiles=None,
            prefer_canvas=True,
            control_scale=True
        )
        
        # 1. Базовый satellite слой (темный)
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='Satellite',
            overlay=False,
            control=False
        ).add_to(m)
        
        # 2. ЯРКИЙ ОРТОФОТОПЛАН - главный слой!
        if self.ortho_info:
            try:
                ortho_path = Path(self.ortho_info['path'])
                if ortho_path.exists():
                    print(f"⏳ Обработка ортофотоплана (максимальное качество)...")
                    
                    bounds = self.ortho_info['bounds']
                    ortho_png = "dji_ortho.png"
                    
                    with rasterio.open(ortho_path) as src:
                        # Читаем с МИНИМАЛЬНЫМ даунсемплингом для максимальной четкости
                        scale = 1  # БЕЗ уменьшения!
                        data = src.read(
                            out_shape=(
                                src.count,
                                int(src.height / scale),
                                int(src.width / scale)
                            ),
                            resampling=rasterio.enums.Resampling.lanczos
                        )
                        
                        # RGB
                        if data.shape[0] >= 3:
                            img_data = np.dstack([data[i] for i in range(3)])
                        else:
                            img_data = np.dstack([data[0]] * 3)
                        
                        # СИЛЬНОЕ улучшение контраста и яркости
                        for i in range(3):
                            channel = img_data[:,:,i]
                            # Stretch histogram
                            p1, p99 = np.percentile(channel[channel > 0], (1, 99))
                            channel = np.clip((channel - p1) / (p99 - p1) * 255, 0, 255)
                            # Увеличение яркости на 20%
                            channel = np.clip(channel * 1.2, 0, 255)
                            img_data[:,:,i] = channel
                        
                        img_data = img_data.astype(np.uint8)
                        
                        # Сохраняем с МАКСИМАЛЬНЫМ качеством
                        Image.fromarray(img_data).save(ortho_png, quality=100, optimize=False)
                    
                    # Добавляем ортофото с ПОЛНОЙ непрозрачностью
                    folium.raster_layers.ImageOverlay(
                        image=ortho_png,
                        bounds=[
                            [bounds['south'], bounds['west']],
                            [bounds['north'], bounds['east']]
                        ],
                        opacity=1.0,  # 100%
                        name='Ортофотоплан',
                        interactive=False,
                        cross_origin=False,
                        zindex=1
                    ).add_to(m)
                    
                    print(f"✓ Ортофотоплан добавлен (100% яркость, максимальное качество)")
            except Exception as e:
                print(f"⚠️ Ошибка: {e}")
                import traceback
                traceback.print_exc()
        
        # 3. ЦВЕТНЫЕ МАРКЕРЫ - как на скриншоте!
        print(f"⏳ Добавление {len(self.data):,} цветных маркеров...")
        
        min_temp = self.data['temperature'].min()
        max_temp = self.data['temperature'].max()
        mean_temp = self.data['temperature'].mean()
        
        # Создаем группы по цветам
        blue_group = folium.FeatureGroup(name='❄️ Холодные зоны', show=True)
        lightblue_group = folium.FeatureGroup(name='🌊 Прохладные зоны', show=True)
        orange_group = folium.FeatureGroup(name='☀️ Теплые зоны', show=True)
        red_group = folium.FeatureGroup(name='🔥 Горячие зоны', show=True)
        
        # Счетчики
        counts = {'blue': 0, 'lightblue': 0, 'orange': 0, 'red': 0}
        
        for _, row in self.data.iterrows():
            color = self.get_marker_color(row['temperature'], min_temp, max_temp)
            counts[color] += 1
            
            # Определяем группу
            if color == 'blue':
                group = blue_group
            elif color == 'lightblue':
                group = lightblue_group
            elif color == 'orange':
                group = orange_group
            else:
                group = red_group
            
            # Создаем маркер (маленькие круги как на скриншоте)
            folium.CircleMarker(
                location=[row['latitude'], row['longitude']],
                radius=4,  # Маленькие
                popup=folium.Popup(
                    f"""
                    <div style='width: 200px; text-align: center; font-family: Arial;'>
                        <h3 style='margin: 5px; color: {color};'>
                            {row['temperature']:.1f}°C
                        </h3>
                        <hr style='margin: 5px 0;'>
                        <p style='margin: 5px; font-size: 11px;'>
                            <b>📍 GPS:</b><br>
                            {row['latitude']:.6f}°, {row['longitude']:.6f}°
                        </p>
                        <p style='margin: 5px; font-size: 11px;'>
                            <b>📁 Файл:</b><br>
                            <small>{Path(row['filename']).name}</small>
                        </p>
                    </div>
                    """,
                    max_width=220
                ),
                tooltip=f"🌡️ {row['temperature']:.1f}°C",
                color='white',
                weight=1,
                fill=True,
                fillColor=color,
                fillOpacity=0.8
            ).add_to(group)
        
        # Добавляем группы на карту
        blue_group.add_to(m)
        lightblue_group.add_to(m)
        orange_group.add_to(m)
        red_group.add_to(m)
        
        # 4. Layer Control
        folium.LayerControl(position='topright', collapsed=False).add_to(m)
        
        # 5. ЛЕГЕНДА как на скриншоте (вертикальная, справа)
        legend_html = f"""
        <div style="position: fixed; 
                    top: 80px; left: 20px;
                    width: 70px; height: 320px;
                    background: white;
                    border: 2px solid #333;
                    border-radius: 8px;
                    padding: 12px 8px;
                    font-family: Arial, sans-serif;
                    font-size: 10px;
                    z-index: 9999;
                    box-shadow: 0 5px 15px rgba(0,0,0,0.3);">
            
            <!-- Градиент -->
            <div style="background: linear-gradient(to bottom, 
                        #8B0000 0%,
                        #FF0000 8%,
                        #FF4500 16%,
                        #FF8C00 24%,
                        #FFA500 32%,
                        #FFD700 40%,
                        #90EE90 48%,
                        #00FF00 56%,
                        #00FFFF 64%,
                        #00BFFF 72%,
                        #0080FF 80%,
                        #0000FF 88%,
                        #00008B 100%);
                        height: 220px; width: 30px;
                        margin: 0 auto 8px auto;
                        border: 1px solid #333;
                        border-radius: 3px;"></div>
            
            <!-- Метки -->
            <div style="text-align: center; line-height: 1.3; font-weight: bold; font-size: 9px;">
                <div style="margin: 1px 0; color: #8B0000;">{max_temp:.0f}°C</div>
                <div style="margin: 50px 0 1px 0; color: #666;">°C</div>
                <div style="margin: 50px 0 1px 0; color: #006666;">{mean_temp:.0f}°C</div>
                <div style="margin: 50px 0 1px 0; color: #00008B;">{min_temp:.0f}°C</div>
            </div>
        </div>
        
        <!-- Заголовок -->
        <div style="position: fixed; 
                    top: 12px; left: 50%; transform: translateX(-50%);
                    background: rgba(255,255,255,0.95);
                    border: 2px solid #444;
                    border-radius: 8px;
                    padding: 10px 20px;
                    text-align: center;
                    z-index: 9999;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.3);
                    font-family: Arial, sans-serif;">
            <h3 style="margin: 0; color: #333; font-size: 15px;">
                🚁 DJI Mavic 3T - Термальный анализ
            </h3>
            <p style="margin: 4px 0 0 0; font-size: 11px; color: #666;">
                Диапазон: {min_temp:.1f}°C - {max_temp:.1f}°C | 
                Среднее: {mean_temp:.1f}°C | 
                Точек: {len(self.data):,}
            </p>
        </div>
        
        <!-- Статистика -->
        <div style="position: fixed; 
                    bottom: 30px; left: 20px;
                    background: rgba(255,255,255,0.9);
                    border: 2px solid #333;
                    border-radius: 6px;
                    padding: 8px 12px;
                    z-index: 9999;
                    font-family: Arial, sans-serif;
                    font-size: 10px;
                    box-shadow: 0 3px 10px rgba(0,0,0,0.3);">
            <b>📊 Распределение:</b><br>
            <span style="color: blue;">●</span> Холодные: {counts['blue']:,}<br>
            <span style="color: lightblue;">●</span> Прохладные: {counts['lightblue']:,}<br>
            <span style="color: orange;">●</span> Теплые: {counts['orange']:,}<br>
            <span style="color: red;">●</span> Горячие: {counts['red']:,}
        </div>
        """
        
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # 6. Плагины
        plugins.Fullscreen(
            position='topright',
            title='Полноэкранный режим',
            title_cancel='Выход',
            force_separate_button=True
        ).add_to(m)
        
        plugins.MeasureControl(
            position='topright',
            primary_length_unit='meters',
            secondary_length_unit='kilometers',
            primary_area_unit='sqmeters'
        ).add_to(m)
        
        # Сохраняем
        m.save(output_path)
        
        print(f"\n✅ DJI-style карта сохранена: {output_path}")
        print(f"📊 Статистика:")
        print(f"  • Всего точек: {len(self.data):,}")
        print(f"  • Температуры: {min_temp:.1f}°C - {max_temp:.1f}°C")
        print(f"  • Средняя: {mean_temp:.1f}°C")
        print(f"  • Холодных (синих): {counts['blue']:,}")
        print(f"  • Прохладных (голубых): {counts['lightblue']:,}")
        print(f"  • Теплых (оранжевых): {counts['orange']:,}")
        print(f"  • Горячих (красных): {counts['red']:,}")
        
        return output_path


def create_map():
    """Создание DJI-style карты"""
    
    print("="*70)
    print("🎨 Создание карты в стиле DJI (ТОЧНАЯ КОПИЯ)")
    print("="*70)
    
    mapper = DJIStyleMap()
    output = mapper.create_dji_map()
    
    print("\n" + "="*70)
    print("✅ ГОТОВО!")
    print("="*70)
    print(f"\n🌐 Откройте: {output}")
    print("\n✨ КАК НА СКРИНШОТЕ:")
    print("  ✅ ЯРКИЙ ортофотоплан - видна техника, здания, дороги")
    print("  ✅ Цветные маркеры поверх (синие/голубые/оранжевые/красные)")
    print("  ✅ БЕЗ размытого градиента")
    print("  ✅ Четкая визуализация")
    print("  ✅ Вертикальная легенда")
    print("  ✅ Статистика по зонам")
    

if __name__ == "__main__":
    create_map()


#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ПРОФЕССИОНАЛЬНАЯ карта в стиле DJI Thermal Analysis
С температурным градиентом поверх ортофотоплана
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
import matplotlib.pyplot as plt
from matplotlib import cm
from scipy.interpolate import griddata

class ProfessionalThermalMap:
    """Профессиональная карта как на скриншоте DJI"""
    
    def __init__(self, csv_path: str = "thermal_layers.csv"):
        self.csv_path = csv_path
        self.data = None
        self.ortho_info = None
        
    def load_data(self, max_points: int = 100000):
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
    
    def create_thermal_overlay(self, bounds):
        """Создание полупрозрачного температурного слоя поверх ортофото"""
        print("⏳ Создание температурного градиента...")
        
        # Определяем границы
        lat_min, lat_max = self.data['latitude'].min(), self.data['latitude'].max()
        lon_min, lon_max = self.data['longitude'].min(), self.data['longitude'].max()
        
        # Создаем плотную сетку для smooth градиента
        grid_size = 500  # Высокое разрешение
        lat_grid = np.linspace(lat_min, lat_max, grid_size)
        lon_grid = np.linspace(lon_min, lon_max, grid_size)
        lon_mesh, lat_mesh = np.meshgrid(lon_grid, lat_grid)
        
        # Интерполируем температуры
        temp_grid = griddata(
            (self.data['latitude'], self.data['longitude']),
            self.data['temperature'],
            (lat_mesh, lon_mesh),
            method='cubic',
            fill_value=np.nan
        )
        
        # Создаем цветовую карту (синий→фиолетовый→красный как на скриншоте)
        # Используем jet colormap
        cmap = cm.get_cmap('jet')
        
        # Нормализуем температуры
        temp_min = np.nanmin(temp_grid)
        temp_max = np.nanmax(temp_grid)
        temp_norm = (temp_grid - temp_min) / (temp_max - temp_min)
        
        # Применяем цветовую карту
        thermal_rgba = cmap(temp_norm)
        
        # Устанавливаем прозрачность: прозрачно где нет данных, полупрозрачно где есть
        alpha = np.where(np.isnan(temp_grid), 0, 0.65)  # 65% непрозрачность
        thermal_rgba[:, :, 3] = alpha
        
        # Конвертируем в uint8
        thermal_img = (thermal_rgba * 255).astype(np.uint8)
        
        # Сохраняем как PNG
        output_path = "thermal_gradient_overlay.png"
        Image.fromarray(thermal_img).save(output_path)
        
        print(f"✓ Температурный градиент создан: {output_path}")
        return output_path, (lat_min, lat_max, lon_min, lon_max)
    
    def create_professional_map(self, output_path: str = "professional_thermal_map.html"):
        """Создание профессиональной карты"""
        
        if self.data is None:
            self.load_data()
        
        self.load_orthomosaic_info()
        
        # Центр карты
        center_lat = self.data['latitude'].mean()
        center_lon = self.data['longitude'].mean()
        
        # Создаем базовую карту
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=18,  # Максимальное приближение
            tiles=None,
            prefer_canvas=True,
            control_scale=True  # Масштабная линейка
        )
        
        # 1. Базовый satellite слой
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='Satellite',
            overlay=False,
            control=False
        ).add_to(m)
        
        # 2. ЯРКИЙ ОРТОФОТОПЛАН (100% непрозрачность)
        if self.ortho_info:
            try:
                ortho_path = Path(self.ortho_info['path'])
                if ortho_path.exists():
                    print(f"⏳ Обработка ортофотоплана...")
                    
                    bounds = self.ortho_info['bounds']
                    ortho_png = "professional_ortho.png"
                    
                    with rasterio.open(ortho_path) as src:
                        # Читаем с высоким качеством
                        scale = 1.5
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
                        
                        # Сильное улучшение контраста
                        for i in range(3):
                            channel = img_data[:,:,i]
                            p1, p99 = np.percentile(channel, (1, 99))
                            channel = np.clip((channel - p1) / (p99 - p1) * 255, 0, 255)
                            img_data[:,:,i] = channel
                        
                        img_data = img_data.astype(np.uint8)
                        Image.fromarray(img_data).save(ortho_png, quality=100)
                    
                    # Добавляем ортофото
                    folium.raster_layers.ImageOverlay(
                        image=ortho_png,
                        bounds=[
                            [bounds['south'], bounds['west']],
                            [bounds['north'], bounds['east']]
                        ],
                        opacity=1.0,
                        name='Ортофотоплан',
                        interactive=False,
                        cross_origin=False,
                        zindex=1
                    ).add_to(m)
                    
                    print(f"✓ Ортофотоплан добавлен")
                    
                    # 3. ТЕМПЕРАТУРНЫЙ ГРАДИЕНТ ПОВЕРХ
                    thermal_overlay, thermal_bounds = self.create_thermal_overlay(bounds)
                    
                    folium.raster_layers.ImageOverlay(
                        image=thermal_overlay,
                        bounds=[
                            [thermal_bounds[0], thermal_bounds[2]],
                            [thermal_bounds[1], thermal_bounds[3]]
                        ],
                        opacity=1.0,  # Прозрачность уже в изображении
                        name='Температурный слой',
                        interactive=True,
                        cross_origin=False,
                        zindex=2
                    ).add_to(m)
                    
                    print(f"✓ Температурный слой наложен")
            except Exception as e:
                print(f"⚠️ Ошибка: {e}")
                import traceback
                traceback.print_exc()
        
        # 4. Интерактивные маркеры для детальной информации
        print("⏳ Добавление интерактивных маркеров...")
        
        # Берем каждую 100-ю точку для маркеров
        marker_data = self.data.iloc[::100]
        
        min_temp = self.data['temperature'].min()
        max_temp = self.data['temperature'].max()
        
        for _, row in marker_data.iterrows():
            # Цвет маркера по температуре
            temp_norm = (row['temperature'] - min_temp) / (max_temp - min_temp)
            
            if temp_norm < 0.33:
                color = 'blue'
                icon = 'snowflake'
            elif temp_norm < 0.66:
                color = 'orange'
                icon = 'sun'
            else:
                color = 'red'
                icon = 'fire'
            
            folium.Marker(
                location=[row['latitude'], row['longitude']],
                popup=folium.Popup(
                    f"""
                    <div style='width: 220px; text-align: center; font-family: Arial;'>
                        <h3 style='margin: 5px; color: {color};'>
                            {row['temperature']:.2f}°C
                        </h3>
                        <hr style='margin: 5px 0;'>
                        <p style='margin: 5px; font-size: 11px;'>
                            <b>📍 GPS:</b><br>
                            {row['latitude']:.6f}°<br>
                            {row['longitude']:.6f}°
                        </p>
                        <p style='margin: 5px; font-size: 11px;'>
                            <b>📁 Файл:</b><br>
                            {Path(row['filename']).name}
                        </p>
                    </div>
                    """,
                    max_width=250
                ),
                tooltip=f"🌡️ {row['temperature']:.1f}°C",
                icon=folium.Icon(color=color, icon=icon, prefix='fa')
            ).add_to(m)
        
        # 5. ЛЕГЕНДА В СТИЛЕ DJI
        min_temp_data = self.data['temperature'].min()
        max_temp_data = self.data['temperature'].max()
        mean_temp = self.data['temperature'].mean()
        
        # Создаем HTML для вертикальной градиентной легенды
        legend_html = f"""
        <div style="position: fixed; 
                    top: 80px; left: 20px;
                    width: 80px; height: 350px;
                    background: white;
                    border: 2px solid #333;
                    border-radius: 10px;
                    padding: 15px 10px;
                    font-family: Arial, sans-serif;
                    font-size: 11px;
                    z-index: 9999;
                    box-shadow: 0 5px 15px rgba(0,0,0,0.3);">
            
            <!-- Градиент -->
            <div style="background: linear-gradient(to bottom, 
                        rgb(128,0,0) 0%,
                        rgb(255,0,0) 10%,
                        rgb(255,128,0) 25%,
                        rgb(255,255,0) 40%,
                        rgb(0,255,0) 50%,
                        rgb(0,255,255) 60%,
                        rgb(0,128,255) 75%,
                        rgb(0,0,255) 90%,
                        rgb(0,0,128) 100%);
                        height: 250px; width: 35px;
                        margin: 0 auto 10px auto;
                        border: 1px solid #333;
                        border-radius: 3px;"></div>
            
            <!-- Метки температур -->
            <div style="text-align: center; line-height: 1.2; font-weight: bold;">
                <div style="margin: 2px 0; color: #800000;">{max_temp_data:.1f}</div>
                <div style="margin: 60px 0 2px 0; color: #666;">°C</div>
                <div style="margin: 60px 0 2px 0; color: #006666;">{mean_temp:.1f}</div>
                <div style="margin: 60px 0 2px 0; color: #000080;">{min_temp_data:.1f}</div>
            </div>
        </div>
        
        <!-- Заголовок -->
        <div style="position: fixed; 
                    top: 15px; left: 50%; transform: translateX(-50%);
                    background: rgba(255,255,255,0.95);
                    border: 2px solid #333;
                    border-radius: 10px;
                    padding: 12px 25px;
                    text-align: center;
                    z-index: 9999;
                    box-shadow: 0 5px 15px rgba(0,0,0,0.3);
                    font-family: Arial, sans-serif;">
            <h3 style="margin: 0; color: #333; font-size: 16px;">
                🚁 DJI Mavic 3T - Термальный анализ
            </h3>
            <p style="margin: 5px 0 0 0; font-size: 12px; color: #666;">
                Диапазон: {min_temp_data:.1f}°C - {max_temp_data:.1f}°C | 
                Среднее: {mean_temp:.1f}°C | 
                Точек: {len(self.data):,}
            </p>
        </div>
        
        <!-- Информация о масштабе -->
        <div style="position: fixed; 
                    bottom: 40px; left: 20px;
                    background: rgba(255,255,255,0.9);
                    border: 2px solid #333;
                    border-radius: 5px;
                    padding: 8px 12px;
                    z-index: 9999;
                    font-family: Arial, sans-serif;
                    font-size: 11px;
                    box-shadow: 0 3px 10px rgba(0,0,0,0.3);">
            <b>📏 Масштаб:</b> Используйте колесико мыши<br>
            <b>🖱️ Клик:</b> Детальная информация
        </div>
        """
        
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # 6. Fullscreen plugin
        plugins.Fullscreen(
            position='topright',
            title='Полноэкранный режим',
            title_cancel='Выход',
            force_separate_button=True
        ).add_to(m)
        
        # 7. Measure tool
        plugins.MeasureControl(
            position='topright',
            primary_length_unit='meters',
            secondary_length_unit='kilometers',
            primary_area_unit='sqmeters'
        ).add_to(m)
        
        # Сохраняем
        m.save(output_path)
        
        print(f"\n✅ Профессиональная карта сохранена: {output_path}")
        print(f"📊 Статистика:")
        print(f"  • Всего точек: {len(self.data):,}")
        print(f"  • Температуры: {min_temp_data:.1f}°C - {max_temp_data:.1f}°C")
        print(f"  • Средняя: {mean_temp:.1f}°C")
        
        return output_path


def create_map():
    """Создание профессиональной карты"""
    
    print("="*70)
    print("🎨 Создание ПРОФЕССИОНАЛЬНОЙ карты (DJI Style)")
    print("="*70)
    
    mapper = ProfessionalThermalMap()
    output = mapper.create_professional_map()
    
    print("\n" + "="*70)
    print("✅ ГОТОВО!")
    print("="*70)
    print(f"\n🌐 Откройте: {output}")
    print("\n✨ ОСОБЕННОСТИ:")
    print("  ✅ Яркий ортофотоплан (как на скриншоте)")
    print("  ✅ Полупрозрачный температурный градиент поверх")
    print("  ✅ Вертикальная легенда (синий→красный)")
    print("  ✅ Четко видны горячие и холодные участки")
    print("  ✅ Интерактивные маркеры с деталями")
    print("  ✅ Measure tool для измерений")
    print("  ✅ Fullscreen режим")
    

if __name__ == "__main__":
    create_map()










#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модуль для визуализации термальных данных в виде полос/лент (изотермы)
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import pandas as pd
import numpy as np
import folium
from pathlib import Path
from scipy.interpolate import griddata
from scipy.ndimage import gaussian_filter
import json


class ThermalBandVisualizer:
    """Создание визуализации термальных данных в виде температурных полос"""
    
    def __init__(self, csv_path: str):
        self.csv_path = csv_path
        self.data = None
        
    def load_data(self):
        """Загрузка данных из CSV"""
        self.data = pd.read_csv(self.csv_path)
        # Фильтруем данные с GPS
        self.data = self.data[
            self.data['latitude'].notna() & 
            self.data['longitude'].notna() &
            self.data['temperature'].notna()
        ]
        print(f"✓ Загружено {len(self.data)} точек с GPS и температурой")
        return self.data
    
    def create_temperature_bands(self, num_bands: int = 10):
        """
        Создание температурных полос (изотерм)
        
        Args:
            num_bands: Количество температурных диапазонов
        """
        if self.data is None:
            self.load_data()
        
        # Определяем диапазоны температур
        temp_min = self.data['temperature'].min()
        temp_max = self.data['temperature'].max()
        
        print(f"Диапазон температур: {temp_min:.1f}°C - {temp_max:.1f}°C")
        
        # Создаем границы полос
        band_edges = np.linspace(temp_min, temp_max, num_bands + 1)
        
        # Присваиваем каждой точке номер полосы
        self.data['band'] = pd.cut(
            self.data['temperature'], 
            bins=band_edges, 
            labels=range(num_bands),
            include_lowest=True
        )
        
        return band_edges
    
    def get_band_color(self, band_idx: int, num_bands: int):
        """
        Получение цвета для полосы по индексу
        
        Градиент: синий -> голубой -> зеленый -> желтый -> оранжевый -> красный
        """
        # Нормализуем индекс от 0 до 1
        ratio = band_idx / (num_bands - 1) if num_bands > 1 else 0
        
        # Определяем цвет по градиенту
        if ratio < 0.2:
            # Синий -> голубой
            r = int(0 + (0 - 0) * (ratio / 0.2))
            g = int(0 + (255 - 0) * (ratio / 0.2))
            b = int(255)
            return f'#{r:02x}{g:02x}{b:02x}'
        elif ratio < 0.4:
            # Голубой -> зеленый
            local_ratio = (ratio - 0.2) / 0.2
            r = int(0)
            g = int(255)
            b = int(255 - 255 * local_ratio)
            return f'#{r:02x}{g:02x}{b:02x}'
        elif ratio < 0.6:
            # Зеленый -> желтый
            local_ratio = (ratio - 0.4) / 0.2
            r = int(0 + 255 * local_ratio)
            g = int(255)
            b = int(0)
            return f'#{r:02x}{g:02x}{b:02x}'
        elif ratio < 0.8:
            # Желтый -> оранжевый
            local_ratio = (ratio - 0.6) / 0.2
            r = int(255)
            g = int(255 - 100 * local_ratio)
            b = int(0)
            return f'#{r:02x}{g:02x}{b:02x}'
        else:
            # Оранжевый -> красный
            local_ratio = (ratio - 0.8) / 0.2
            r = int(255)
            g = int(155 - 155 * local_ratio)
            b = int(0)
            return f'#{r:02x}{g:02x}{b:02x}'
    
    def create_band_map(
        self, 
        output_path: str = "thermal_band_map.html",
        num_bands: int = 10,
        orthomosaic_json: str = None
    ):
        """
        Создание карты с температурными полосами
        
        Args:
            output_path: Путь для сохранения HTML
            num_bands: Количество температурных полос
            orthomosaic_json: Путь к JSON с метаданными ортофотоплана
        """
        if self.data is None:
            self.load_data()
        
        # Создаем полосы
        band_edges = self.create_temperature_bands(num_bands)
        
        # Центр карты
        center_lat = self.data['latitude'].mean()
        center_lon = self.data['longitude'].mean()
        
        # Создаем карту
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=16,
            tiles='OpenStreetMap'
        )
        
        # Добавляем ортофотоплан (если есть)
        if orthomosaic_json and Path(orthomosaic_json).exists():
            try:
                with open(orthomosaic_json, 'r', encoding='utf-8') as f:
                    tiles_data = json.load(f)
                    if tiles_data:
                        # Берем самый большой
                        ortho_tile = max(
                            [t for t in tiles_data if 'p.tif' in t.get('path', '')],
                            key=lambda x: x['width'] * x['height']
                        )
                        
                        bounds_data = ortho_tile['bounds']
                        
                        if Path(ortho_tile['path']).exists():
                            folium.raster_layers.ImageOverlay(
                                image=ortho_tile['path'],
                                bounds=[
                                    [bounds_data['south'], bounds_data['west']],
                                    [bounds_data['north'], bounds_data['east']]
                                ],
                                opacity=0.7,
                                name='📸 Ортофотоплан',
                                overlay=False,
                                control=True
                            ).add_to(m)
                            print(f"✓ Добавлен ортофотоплан: {Path(ortho_tile['path']).name}")
            except Exception as e:
                print(f"⚠️ Не удалось загрузить ортофотоплан: {e}")
        
        # Добавляем спутниковую подложку
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='🛰️ Спутник',
            overlay=False,
            control=True
        ).add_to(m)
        
        # Создаем группы для каждой полосы
        band_groups = {}
        for i in range(num_bands):
            band_groups[i] = folium.FeatureGroup(
                name=f'Полоса {i+1}: {band_edges[i]:.1f}-{band_edges[i+1]:.1f}°C',
                show=True
            )
        
        # Группируем точки по координатам для уменьшения количества маркеров
        grid_size = 0.0001  # ~10 метров
        self.data['lat_grid'] = (self.data['latitude'] / grid_size).round() * grid_size
        self.data['lon_grid'] = (self.data['longitude'] / grid_size).round() * grid_size
        
        grouped = self.data.groupby(['lat_grid', 'lon_grid', 'band']).agg({
            'temperature': ['min', 'max', 'mean', 'count']
        }).reset_index()
        
        grouped.columns = ['lat', 'lon', 'band', 'temp_min', 'temp_max', 'temp_mean', 'count']
        
        print(f"Создание {len(grouped)} маркеров для {num_bands} полос...")
        
        # Добавляем маркеры для каждой полосы
        for band_idx in range(num_bands):
            band_data = grouped[grouped['band'] == band_idx]
            color = self.get_band_color(band_idx, num_bands)
            
            for _, row in band_data.iterrows():
                folium.CircleMarker(
                    location=[row['lat'], row['lon']],
                    radius=5,
                    color=color,
                    fill=True,
                    fillColor=color,
                    fillOpacity=0.7,
                    popup=folium.Popup(
                        f"<b>Полоса {band_idx+1}</b><br>"
                        f"🌡️ Средняя: {row['temp_mean']:.1f}°C<br>"
                        f"📊 Диапазон: {row['temp_min']:.1f} - {row['temp_max']:.1f}°C<br>"
                        f"📍 Точек: {int(row['count'])}",
                        max_width=250
                    ),
                    tooltip=f"{row['temp_mean']:.1f}°C"
                ).add_to(band_groups[band_idx])
        
        # Добавляем все группы на карту
        for group in band_groups.values():
            group.add_to(m)
        
        # Добавляем легенду
        legend_html = self._create_legend(band_edges, num_bands)
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # Добавляем контроль слоев
        folium.LayerControl(collapsed=False).add_to(m)
        
        # Сохраняем
        m.save(output_path)
        print(f"\n✓ Карта с температурными полосами сохранена: {output_path}")
        print(f"📊 Создано {num_bands} температурных полос")
        print(f"📍 Отображено {len(grouped)} уникальных зон")
        
        return output_path
    
    def _create_legend(self, band_edges, num_bands):
        """Создание HTML-легенды для карты"""
        legend_html = '''
        <div style="
            position: fixed; 
            bottom: 50px; 
            right: 50px; 
            width: 220px; 
            background-color: white; 
            border: 2px solid grey; 
            border-radius: 10px;
            z-index: 9999; 
            font-size: 14px;
            padding: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        ">
        <p style="margin: 0 0 10px 0; font-weight: bold; text-align: center;">
            🌡️ Температурные полосы
        </p>
        <div style="max-height: 400px; overflow-y: auto;">
        '''
        
        for i in range(num_bands):
            color = self.get_band_color(i, num_bands)
            legend_html += f'''
            <div style="margin: 5px 0; display: flex; align-items: center;">
                <div style="
                    width: 30px; 
                    height: 20px; 
                    background-color: {color}; 
                    border: 1px solid #333;
                    margin-right: 10px;
                "></div>
                <span>{band_edges[i]:.1f} - {band_edges[i+1]:.1f}°C</span>
            </div>
            '''
        
        legend_html += '</div></div>'
        return legend_html


def create_thermal_band_visualization(
    csv_path: str = "thermal_layers.csv",
    output_path: str = "thermal_band_map.html",
    num_bands: int = 10,
    orthomosaic_json: str = "orthomosaic_tiles_fixed.json"
):
    """
    Быстрая функция для создания визуализации с температурными полосами
    
    Args:
        csv_path: Путь к CSV с данными
        output_path: Путь для сохранения HTML
        num_bands: Количество температурных полос (по умолчанию 10)
        orthomosaic_json: Путь к JSON с ортофотопланом
    """
    visualizer = ThermalBandVisualizer(csv_path)
    return visualizer.create_band_map(
        output_path=output_path,
        num_bands=num_bands,
        orthomosaic_json=orthomosaic_json
    )


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Создание визуализации с температурными полосами')
    parser.add_argument('--csv', default='thermal_layers.csv', help='Путь к CSV с данными')
    parser.add_argument('--output', default='thermal_band_map.html', help='Путь для сохранения HTML')
    parser.add_argument('--bands', type=int, default=10, help='Количество температурных полос')
    parser.add_argument('--ortho', default='orthomosaic_tiles_fixed.json', help='JSON с ортофотопланом')
    
    args = parser.parse_args()
    
    print("="*70)
    print("🌡️ Создание визуализации с температурными полосами")
    print("="*70)
    
    create_thermal_band_visualization(
        csv_path=args.csv,
        output_path=args.output,
        num_bands=args.bands,
        orthomosaic_json=args.ortho
    )
    
    print(f"\n✅ Готово! Откройте файл: {args.output}")











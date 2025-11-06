#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Интерактивная температурная карта с ортофотопланом
При наведении на точку показывается температура и координаты
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
from scipy.interpolate import griddata
import json

class InteractiveThermalMap:
    """Интерактивная карта с hover tooltips"""
    
    def __init__(self, csv_path: str = "thermal_layers.csv"):
        self.csv_path = csv_path
        self.data = None
        self.ortho_info = None
        
    def load_data(self, sample_rate: int = 50):
        """Загрузка данных"""
        print(f"⏳ Загрузка данных (каждая {sample_rate}-я точка)...")
        self.data = pd.read_csv(self.csv_path, skiprows=lambda i: i % sample_rate != 0)
        self.data = self.data[
            self.data['latitude'].notna() & 
            self.data['longitude'].notna() &
            self.data['temperature'].notna()
        ]
        print(f"✓ Загружено {len(self.data):,} точек")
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
    
    def create_interactive_map(self, output_path: str = "interactive_thermal_map.html"):
        """Создание интерактивной карты с hover tooltips"""
        
        if self.data is None:
            self.load_data()
        
        self.load_orthomosaic_info()
        
        # Создаем сетку для интерполяции
        lat_min, lat_max = self.data['latitude'].min(), self.data['latitude'].max()
        lon_min, lon_max = self.data['longitude'].min(), self.data['longitude'].max()
        
        # Более плотная сетка для smooth визуализации
        grid_size = 200
        lat_grid = np.linspace(lat_min, lat_max, grid_size)
        lon_grid = np.linspace(lon_min, lon_max, grid_size)
        lon_mesh, lat_mesh = np.meshgrid(lon_grid, lat_grid)
        
        print("⏳ Интерполяция температур...")
        temp_grid = griddata(
            (self.data['latitude'], self.data['longitude']),
            self.data['temperature'],
            (lat_mesh, lon_mesh),
            method='cubic',
            fill_value=self.data['temperature'].mean()
        )
        
        # Создаем figure
        fig = go.Figure()
        
        # 0. Добавляем ортофотоплан как подложку (если есть)
        if self.ortho_info:
            try:
                import rasterio
                from PIL import Image
                import io as pio
                import base64
                
                ortho_path = Path(self.ortho_info['path'])
                if ortho_path.exists():
                    print(f"⏳ Загрузка ортофотоплана...")
                    
                    with rasterio.open(ortho_path) as src:
                        # Читаем изображение (берем RGB каналы если есть, или первый канал)
                        if src.count >= 3:
                            ortho_img = np.dstack([src.read(i) for i in range(1, 4)])
                        else:
                            ortho_img = src.read(1)
                        
                        # Нормализуем для отображения
                        ortho_img = ((ortho_img - ortho_img.min()) / 
                                    (ortho_img.max() - ortho_img.min()) * 255).astype(np.uint8)
                        
                        bounds = self.ortho_info['bounds']
                        
                        # Добавляем как фоновое изображение
                        fig.add_layout_image(
                            dict(
                                source=Image.fromarray(ortho_img),
                                xref="x",
                                yref="y",
                                x=bounds['west'],
                                y=bounds['north'],
                                sizex=bounds['east'] - bounds['west'],
                                sizey=bounds['north'] - bounds['south'],
                                sizing="stretch",
                                opacity=0.5,
                                layer="below"
                            )
                        )
                        print(f"✓ Ортофотоплан добавлен как подложка")
            except Exception as e:
                print(f"⚠️ Не удалось загрузить ортофотоплан: {e}")
        
        # 1. Добавляем temperature heatmap с интерактивностью
        fig.add_trace(go.Heatmap(
            x=lon_grid,
            y=lat_grid,
            z=temp_grid,
            colorscale='Jet',
            opacity=0.7,
            colorbar=dict(
                title=dict(text="Температура °C", side="right"),
                thickness=20,
                len=0.7,
                x=1.02
            ),
            hovertemplate='<b>Координаты:</b><br>' +
                         'Широта: %{y:.6f}°<br>' +
                         'Долгота: %{x:.6f}°<br>' +
                         '<b>Температура: %{z:.1f}°C</b><br>' +
                         '<extra></extra>',
            name='Температурная карта'
        ))
        
        # 2. Добавляем scatter с точными точками для детального hover
        # Семплируем для производительности
        sample_points = self.data.sample(min(5000, len(self.data)))
        
        fig.add_trace(go.Scattergl(
            x=sample_points['longitude'],
            y=sample_points['latitude'],
            mode='markers',
            marker=dict(
                size=3,
                color=sample_points['temperature'],
                colorscale='Jet',
                showscale=False,
                line=dict(width=0.5, color='white')
            ),
            text=sample_points.apply(lambda row: 
                f"<b>Точное измерение</b><br>" +
                f"Файл: {Path(row['filename']).name}<br>" +
                f"Координаты: {row['latitude']:.6f}°, {row['longitude']:.6f}°<br>" +
                f"<b>Температура: {row['temperature']:.2f}°C</b>", 
                axis=1
            ),
            hovertemplate='%{text}<extra></extra>',
            name='Точки измерений',
            visible='legendonly'  # Скрыты по умолчанию, можно включить
        ))
        
        # 3. Добавляем горячие точки (> 50°C)
        hot_points = self.data[self.data['temperature'] > 50]
        if len(hot_points) > 0:
            hot_sample = hot_points.sample(min(500, len(hot_points)))
            fig.add_trace(go.Scattergl(
                x=hot_sample['longitude'],
                y=hot_sample['latitude'],
                mode='markers',
                marker=dict(
                    size=8,
                    color='red',
                    symbol='x',
                    line=dict(width=2, color='darkred')
                ),
                text=hot_sample.apply(lambda row: 
                    f"<b>⚠️ ГОРЯЧАЯ ТОЧКА</b><br>" +
                    f"Температура: {row['temperature']:.1f}°C<br>" +
                    f"Координаты: {row['latitude']:.6f}°, {row['longitude']:.6f}°<br>" +
                    f"Файл: {Path(row['filename']).name}", 
                    axis=1
                ),
                hovertemplate='%{text}<extra></extra>',
                name='🔥 Горячие точки (>50°C)'
            ))
        
        # Настройка layout
        fig.update_layout(
            title=dict(
                text='🌡️ Интерактивная температурная карта с ортофотопланом',
                x=0.5,
                xanchor='center',
                font=dict(size=20, color='white')
            ),
            xaxis=dict(
                title='Долгота',
                showgrid=True,
                gridcolor='rgba(128, 128, 128, 0.3)',
                zeroline=False,
                color='white'
            ),
            yaxis=dict(
                title='Широта',
                showgrid=True,
                gridcolor='rgba(128, 128, 128, 0.3)',
                zeroline=False,
                scaleanchor='x',
                scaleratio=1,
                color='white'
            ),
            plot_bgcolor='rgb(26, 26, 26)',
            paper_bgcolor='rgb(26, 26, 26)',
            font=dict(color='white'),
            hovermode='closest',
            width=1600,
            height=900,
            showlegend=True,
            legend=dict(
                yanchor="top",
                y=0.99,
                xanchor="left",
                x=0.01,
                bgcolor='rgba(0,0,0,0.5)',
                bordercolor='white',
                borderwidth=1
            )
        )
        
        # Добавляем аннотации с информацией
        annotations = []
        
        # Статистика
        temp_stats = f"Min: {self.data['temperature'].min():.1f}°C | " \
                    f"Max: {self.data['temperature'].max():.1f}°C | " \
                    f"Mean: {self.data['temperature'].mean():.1f}°C"
        
        annotations.append(dict(
            text=temp_stats,
            xref="paper", yref="paper",
            x=0.5, y=1.05,
            showarrow=False,
            font=dict(size=14, color='lightgreen'),
            xanchor='center'
        ))
        
        # Инструкция
        annotations.append(dict(
            text="💡 Наведите мышку на карту для просмотра температуры | Кликните на легенду для включения/отключения слоев",
            xref="paper", yref="paper",
            x=0.5, y=-0.05,
            showarrow=False,
            font=dict(size=12, color='lightblue'),
            xanchor='center'
        ))
        
        # Информация об ортофотоплане
        if self.ortho_info:
            ortho_text = f"📸 Ортофотоплан: {self.ortho_info['width']}×{self.ortho_info['height']}px"
            annotations.append(dict(
                text=ortho_text,
                xref="paper", yref="paper",
                x=0.01, y=0.01,
                showarrow=False,
                font=dict(size=10, color='gray'),
                xanchor='left',
                yanchor='bottom'
            ))
        
        fig.update_layout(annotations=annotations)
        
        # Сохраняем
        fig.write_html(output_path)
        
        print(f"\n✅ Интерактивная карта сохранена: {output_path}")
        print(f"📊 Точек данных: {len(self.data):,}")
        print(f"🌡️ Температуры: {self.data['temperature'].min():.1f}°C - {self.data['temperature'].max():.1f}°C")
        print(f"🔥 Горячих точек (>50°C): {len(hot_points):,}")
        
        return output_path


def create_interactive_visualization():
    """Быстрое создание интерактивной карты"""
    
    print("="*70)
    print("🎨 Создание интерактивной температурной карты")
    print("="*70)
    
    mapper = InteractiveThermalMap()
    output = mapper.create_interactive_map()
    
    print("\n" + "="*70)
    print("✅ ГОТОВО!")
    print("="*70)
    print(f"\n🌐 Откройте файл: {output}")
    print("\n💡 Возможности:")
    print("  • Наведите мышку на любую точку - увидите температуру")
    print("  • Увеличивайте/уменьшайте масштаб")
    print("  • Включайте/отключайте слои в легенде")
    print("  • Горячие точки (>50°C) отмечены красными крестиками")
    

if __name__ == "__main__":
    create_interactive_visualization()


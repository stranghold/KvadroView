#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3D-подобная визуализация термальных данных поверх ортофотоплана
Создает вид, похожий на скриншот
"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
import plotly.express as px
from scipy.interpolate import griddata
import json

class Thermal3DVisualizer:
    """Создание 3D-подобной визуализации с ортофотопланом"""
    
    def __init__(self, csv_path: str = "thermal_layers.csv"):
        self.csv_path = csv_path
        self.data = None
        
    def load_data(self, sample_rate: int = 100):
        """Загрузка данных с sampling"""
        print(f"⏳ Загрузка данных (каждая {sample_rate}-я строка)...")
        self.data = pd.read_csv(self.csv_path, skiprows=lambda i: i % sample_rate != 0)
        self.data = self.data[
            self.data['latitude'].notna() & 
            self.data['longitude'].notna() &
            self.data['temperature'].notna()
        ]
        print(f"✓ Загружено {len(self.data):,} точек")
        return self.data
    
    def create_3d_heatmap(self, output_path: str = "thermal_3d_map.html"):
        """Создание 3D тепловой карты в стиле скриншота"""
        
        if self.data is None:
            self.load_data()
        
        # Создаем сетку для интерполяции
        lat_min, lat_max = self.data['latitude'].min(), self.data['latitude'].max()
        lon_min, lon_max = self.data['longitude'].min(), self.data['longitude'].max()
        
        # Создаем регулярную сетку
        grid_size = 100
        lat_grid = np.linspace(lat_min, lat_max, grid_size)
        lon_grid = np.linspace(lon_min, lon_max, grid_size)
        lon_mesh, lat_mesh = np.meshgrid(lon_grid, lat_grid)
        
        # Интерполируем температуру на сетку
        print("⏳ Интерполяция температурных данных...")
        temp_grid = griddata(
            (self.data['latitude'], self.data['longitude']),
            self.data['temperature'],
            (lat_mesh, lon_mesh),
            method='cubic',
            fill_value=self.data['temperature'].mean()
        )
        
        # Создаем 3D surface plot
        fig = go.Figure(data=[
            go.Surface(
                x=lon_mesh,
                y=lat_mesh,
                z=temp_grid,
                colorscale='Jet',  # синий→красный как на скриншоте
                colorbar=dict(
                    title=dict(text="Температура °C", side="right"),
                    tickmode="linear",
                    tick0=temp_grid.min(),
                    dtick=(temp_grid.max() - temp_grid.min()) / 10
                ),
                opacity=0.85,
                name='Температура'
            )
        ])
        
        # Настройка внешнего вида
        fig.update_layout(
            title={
                'text': '🌡️ 3D Термальная карта',
                'x': 0.5,
                'xanchor': 'center',
                'font': {'size': 24, 'color': 'white'}
            },
            scene=dict(
                xaxis_title='Долгота',
                yaxis_title='Широта',
                zaxis_title='Температура (°C)',
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.3),  # 3D вид как на скриншоте
                    center=dict(x=0, y=0, z=0)
                ),
                bgcolor='rgb(26, 26, 26)',
                xaxis=dict(
                    backgroundcolor="rgb(40, 40, 40)",
                    gridcolor="gray",
                    showbackground=True
                ),
                yaxis=dict(
                    backgroundcolor="rgb(40, 40, 40)",
                    gridcolor="gray",
                    showbackground=True
                ),
                zaxis=dict(
                    backgroundcolor="rgb(40, 40, 40)",
                    gridcolor="gray",
                    showbackground=True
                ),
            ),
            paper_bgcolor='rgb(26, 26, 26)',
            plot_bgcolor='rgb(26, 26, 26)',
            font=dict(color='white'),
            width=1400,
            height=800
        )
        
        # Сохраняем
        fig.write_html(output_path)
        print(f"\n✓ 3D карта сохранена: {output_path}")
        print(f"📊 Диапазон температур: {temp_grid.min():.1f}°C - {temp_grid.max():.1f}°C")
        
        return output_path
    
    def create_contour_overlay(self, output_path: str = "thermal_contour_map.html"):
        """Создание изолиний температур (как на скриншоте)"""
        
        if self.data is None:
            self.load_data()
        
        # Создаем figure с contour plot
        fig = go.Figure(data=go.Contour(
            x=self.data['longitude'],
            y=self.data['latitude'],
            z=self.data['temperature'],
            colorscale='Jet',
            contours=dict(
                showlabels=True,
                labelfont=dict(size=12, color='white')
            )
        ))
        
        # Заполняем контуры цветом
        fig.update_traces(
            contours_coloring="fill",
            contours_showlabels=True
        )
        
        # Настройка
        fig.update_layout(
            title='🌡️ Термальные изолинии',
            xaxis_title='Долгота',
            yaxis_title='Широта',
            coloraxis_colorbar_title='Температура °C',
            template='plotly_dark',
            width=1400,
            height=800
        )
        
        fig.write_html(output_path)
        print(f"✓ Карта изолиний сохранена: {output_path}")
        
        return output_path


def create_advanced_visualization():
    """Создание улучшенной визуализации"""
    
    print("="*70)
    print("🎨 Создание 3D-подобной визуализации")
    print("="*70)
    
    visualizer = Thermal3DVisualizer()
    
    # Создаем оба варианта
    print("\n1. 3D Surface карта...")
    map_3d = visualizer.create_3d_heatmap()
    
    print("\n2. Изолинии (контуры)...")
    map_contour = visualizer.create_contour_overlay()
    
    print("\n" + "="*70)
    print("✅ ГОТОВО!")
    print("="*70)
    print(f"\n📂 Созданные файлы:")
    print(f"  • {map_3d} - 3D поверхность")
    print(f"  • {map_contour} - Изолинии")
    print(f"\n🌐 Откройте в браузере для просмотра")
    

if __name__ == "__main__":
    create_advanced_visualization()


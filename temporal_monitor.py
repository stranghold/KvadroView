"""
Временной мониторинг температур для выявления постоянного роста
Важно для складов угля - выявление самовозгорания
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import folium
from folium.plugins import HeatMap, TimeSliderChoropleth
import json


class TemporalThermalMonitor:
    """Мониторинг изменения температур во времени"""
    
    def __init__(self):
        self.data = pd.DataFrame()
        
    def load_time_series_data(self, csv_path: str):
        """Загружает данные временных рядов"""
        self.data = pd.read_csv(csv_path)
        
        # Парсим datetime если есть колонка timestamp
        if 'datetime' in self.data.columns:
            self.data['datetime'] = pd.to_datetime(self.data['datetime'])
        elif 'filename' in self.data.columns:
            # Извлекаем дату из имени файла DJI
            self.data['datetime'] = self.data['filename'].apply(self._extract_dji_date)
        
        print(f"[OK] Loaded {len(self.data)} measurements")
        print(f"  Time range: {self.data['datetime'].min()} to {self.data['datetime'].max()}")
        
    def _extract_dji_date(self, filename: str):
        """Извлекает дату из имени файла DJI_YYYYMMDD_HHMMSS_..."""
        try:
            import re
            if pd.isna(filename):
                return pd.NaT
            
            filename_str = str(filename)
            # Паттерн: DJI_20251021103203_...
            match = re.search(r'DJI_(\d{8})(\d{6})', filename_str)
            if match:
                date_str = match.group(1) + ' ' + match.group(2)
                return datetime.strptime(date_str, '%Y%m%d %H%M%S')
            
            # Альтернативный паттерн с подчеркиванием
            match2 = re.search(r'DJI_(\d{8})_(\d{6})', filename_str)
            if match2:
                date_str = match2.group(1) + ' ' + match2.group(2)
                return datetime.strptime(date_str, '%Y%m%d %H%M%S')
        except Exception as e:
            pass
        return pd.NaT
    
    def detect_temperature_increase(self, coordinates: tuple = None, time_window_hours: int = 24):
        """
        Обнаруживает постоянное увеличение температуры
        
        Args:
            coordinates: (lat, lon) для конкретной точки или None для всех
            time_window_hours: Окно времени для анализа в часах
        """
        # Фильтруем по координатам если заданы
        data = self.data.copy()
        if coordinates:
            lat, lon = coordinates
            data = data[
                (abs(data['latitude'] - lat) < 0.001) & 
                (abs(data['longitude'] - lon) < 0.001)
            ]
        
        if len(data) < 3:
            return None
        
        # Группируем по времени (час)
        data['hour'] = data['datetime'].dt.floor('H')
        hourly_avg = data.groupby('hour')['temperature'].mean().reset_index()
        
        # Проверяем тренд
        if len(hourly_avg) >= 3:
            # Простая линейная регрессия для определения тренда
            x = np.arange(len(hourly_avg))
            y = hourly_avg['temperature'].values
            coeffs = np.polyfit(x, y, 1)
            trend = coeffs[0]  # Наклон
            
            # Если тренд положительный и значимый
            if trend > 0.1:  # Увеличение >0.1°C за период
                return {
                    'coordinates': coordinates,
                    'trend': trend,
                    'current_temp': y[-1],
                    'initial_temp': y[0],
                    'increase': y[-1] - y[0],
                    'alarm': True if y[-1] - y[0] > 5 else False
                }
        
        return None
    
    def find_hotspots_trend(self, threshold_trend: float = 0.5):
        """
        Находит горячие точки с растущей температурой
        
        Args:
            threshold_trend: Минимальный тренд (°C/час) для тревоги
        """
        # Группируем данные по координатам
        grouped = self.data.groupby(['latitude', 'longitude'])
        
        hotspots = []
        for (lat, lon), group in grouped:
            if len(group) < 3:
                continue
            
            # Временные метки
            group = group.sort_values('datetime')
            temps = group['temperature'].values
            
            # Вычисляем тренд
            x = np.arange(len(temps))
            coeffs = np.polyfit(x, temps, 1)
            trend = coeffs[0]
            
            if trend > threshold_trend:
                hotspots.append({
                    'latitude': lat,
                    'longitude': lon,
                    'current_temp': temps[-1],
                    'trend': trend,
                    'measurements': len(group),
                    'time_span': group['datetime'].max() - group['datetime'].min()
                })
        
        hotspots_df = pd.DataFrame(hotspots)
        if len(hotspots_df) > 0:
            print(f"[OK] Found {len(hotspots_df)} hotspots with increasing temperature")
            return hotspots_df.sort_values('trend', ascending=False)
        
        return pd.DataFrame()
    
    def create_temporal_heatmap(self, output_path: str = "temporal_heatmap.html"):
        """Создает интерактивную карту с временным срезом"""
        if len(self.data) == 0:
            print("No data")
            return
        
        center_lat = self.data['latitude'].mean()
        center_lon = self.data['longitude'].mean()
        
        m = folium.Map(location=[center_lat, center_lon], zoom_start=15)
        
        # Добавляем временной слайдер
        # Для каждой временной точки создаем heatmap
        time_points = sorted(self.data['datetime'].unique())
        
        # Группируем данные по времени
        for t in time_points[:10]:  # Берем первые 10 временных точек
            time_data = self.data[self.data['datetime'] == t]
            heat_data = [[row['latitude'], row['longitude'], row['temperature']] 
                         for _, row in time_data.iterrows()]
            
            HeatMap(
                heat_data, 
                name=f'Температура {t.strftime("%H:%M:%S")}',
                show=False,
                overlay=True,
                radius=20,
                blur=15
            ).add_to(m)
        
        folium.LayerControl().add_to(m)
        m.save(output_path)
        print(f"[OK] Saved temporal heatmap to {output_path}")


def analyze_coal_warehouse_monitoring(csv_path: str):
    """
    Анализ мониторинга складов угля на предмет самовозгорания
    
    Args:
        csv_path: Путь к CSV с температурными данными
    """
    monitor = TemporalThermalMonitor()
    monitor.load_time_series_data(csv_path)
    
    print("\n=== Анализ постоянного роста температуры ===\n")
    
    # Ищем горячие точки
    hotspots = monitor.find_hotspots_trend(threshold_trend=0.3)
    
    if len(hotspots) > 0:
        print("\n[WARNING] ОБНАРУЖЕНЫ КРИТИЧЕСКИЕ ЗОНЫ:")
        print("=" * 70)
        for idx, row in hotspots.head(10).iterrows():
            print(f"\n[SPOT] Координаты: {row['latitude']:.6f}, {row['longitude']:.6f}")
            print(f"   Температура: {row['current_temp']:.1f}C")
            print(f"   Тренд роста: {row['trend']:.3f}C/измерение")
            print(f"   Измерений: {row['measurements']}")
            print(f"   Временной интервал: {row['time_span']}")
            
            if row['current_temp'] > 50:
                print(f"   [CRITICAL] Температура выше 50C!")
    else:
        print("\n[OK] Критических зон с ростом температуры не обнаружено")
    
    return hotspots


if __name__ == "__main__":
    # Анализ данных для складов угля
    csv_path = "thermal_layers.csv"
    if Path(csv_path).exists():
        hotspots = analyze_coal_warehouse_monitoring(csv_path)
        
        if len(hotspots) > 0:
            # Сохраняем отчет
            hotspots.to_csv('critical_hotspots.csv', index=False)
            print(f"\n[OK] Сохранен отчет о критических зонах: critical_hotspots.csv")
    else:
        print(f"File not found: {csv_path}")

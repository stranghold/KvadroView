"""
Интерактивная визуализация термальных данных DJI Mavic 3T
Создает интерактивную карту с температурными точками
"""

import pandas as pd
import folium
from folium.plugins import HeatMap, MarkerCluster
import webbrowser
from pathlib import Path
import json


class ThermalVisualizer:
    """Класс для создания интерактивной визуализации термальных данных"""
    
    def __init__(self, csv_path: str = "thermal_analysis.csv"):
        self.csv_path = csv_path
        self.df = None
        self.map = None
        
    def load_data(self) -> pd.DataFrame:
        """Загружает данные из CSV"""
        self.df = pd.read_csv(self.csv_path)
        print(f"Zagruzheno {len(self.df)} zapisey")
        return self.df
    
    def create_interactive_map(self, output_path: str = "thermal_map.html") -> str:
        """Создает интерактивную карту с температурными точками"""
        
        if self.df is None:
            self.load_data()
        
        # Отфильтровываем записи с координатами
        gps_data = self.df[self.df['latitude'].notna() & self.df['longitude'].notna()]
        
        if len(gps_data) == 0:
            print("NET GPS DANNYH DLYA POSTROENIYA KARTY")
            return None
        
        # Центрируем карту на среднем значении координат
        center_lat = gps_data['latitude'].mean()
        center_lon = gps_data['longitude'].mean()
        
        print(f"Tsentr karty: {center_lat:.6f}, {center_lon:.6f}")
        
        # Создаем карту
        self.map = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=15,
            tiles='OpenStreetMap'
        )
        
        # Добавляем слой тепловой карты
        heat_data = []
        for idx, row in gps_data.iterrows():
            if pd.notna(row['mean_temp']):
                heat_data.append([
                    row['latitude'],
                    row['longitude'],
                    row['mean_temp']
                ])
        
        if heat_data:
            HeatMap(
                heat_data,
                name='Тепловая карта температуры',
                radius=30,
                blur=15,
                max_zoom=1
            ).add_to(self.map)
        
        # Добавляем маркеры с температурными данными
        marker_cluster = MarkerCluster(
            name='Точки измерений',
            overlay=True,
            control=True
        ).add_to(self.map)
        
        # Цветовая шкала для маркеров
        min_temp = gps_data['mean_temp'].min()
        max_temp = gps_data['mean_temp'].max()
        temp_range = max_temp - min_temp if max_temp != min_temp else 1
        
        def get_color(temp):
            """Возвращает цвет в зависимости от температуры"""
            if pd.isna(temp):
                return 'gray'
            
            normalized = (temp - min_temp) / temp_range
            
            if normalized < 0.25:
                return 'blue'
            elif normalized < 0.5:
                return 'green'
            elif normalized < 0.75:
                return 'orange'
            else:
                return 'red'
        
        # Добавляем маркеры для каждой точки
        for idx, row in gps_data.iterrows():
            if pd.isna(row['latitude']) or pd.isna(row['longitude']):
                continue
            
            temp = row['mean_temp']
            filename = row['filename']
            
            # Создаем HTML для popup
            popup_html = f"""
            <div style="font-family: Arial;">
                <h4>{filename}</h4>
                <hr>
                <p><strong>Temperatura:</strong> {temp:.1f}C</p>
                <p><strong>Vremya:</strong> {row.get('timestamp', 'N/A')}</p>
                <p><strong>Koordinaty:</strong><br>
                   Lat: {row['latitude']:.6f}<br>
                   Lon: {row['longitude']:.6f}</p>
                <p><strong>Diapazon:</strong><br>
                   Max: {row.get('max_temp', 'N/A')}°C<br>
                   Min: {row.get('min_temp', 'N/A')}°C</p>
            </div>
            """
            
            icon_color = get_color(temp)
            
            folium.CircleMarker(
                location=[row['latitude'], row['longitude']],
                popup=folium.Popup(popup_html, max_width=300),
                tooltip=f"{filename}\n{temp:.1f}°C",
                radius=8,
                fill=True,
                color='white',
                fillColor=icon_color,
                fillOpacity=0.7,
                weight=2
            ).add_to(marker_cluster)
        
        # Добавляем легенду
        legend_html = f'''
        <div style="position: fixed; 
                    bottom: 50px; left: 50px; width: 200px; height: 150px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 10px">
        <h4>Legenda temperatury</h4>
        <p><span style="color:blue">■</span> Низкая (< {min_temp + temp_range*0.25:.1f}°C)</p>
        <p><span style="color:green">■</span> Средняя</p>
        <p><span style="color:orange">■</span> Высокая</p>
        <p><span style="color:red">■</span> Очень высокая (>{min_temp + temp_range*0.75:.1f}°C)</p>
        <hr>
        <p><strong>Всего точек:</strong> {len(gps_data)}</p>
        </div>
        '''
        
        self.map.get_root().html.add_child(folium.Element(legend_html))
        
        # Добавляем слой контроля
        folium.LayerControl().add_to(self.map)
        
        # Сохраняем карту
        self.map.save(output_path)
        print(f"Interaktivnaya karta sohranena: {output_path}")
        
        return output_path
    
    def create_statistics_chart(self, output_path: str = "thermal_stats.html"):
        """Создает HTML страницу со статистикой"""
        
        if self.df is None:
            self.load_data()
        
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        
        # Фильтруем данные
        valid_temp_data = self.df[self.df['mean_temp'].notna()]
        
        if len(valid_temp_data) == 0:
            print("NET TERMALNYH DANNYH")
            return
        
        # Создаем subplots
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('Распределение температур', 'Временная последовательность', 
                          'Географическая карта', 'Статистика'),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"type": "scattermapbox"}, {"type": "table"}]]
        )
        
        # Гистограмма распределения
        fig.add_trace(
            go.Histogram(x=valid_temp_data['mean_temp'], nbinsx=30, name='Температура'),
            row=1, col=1
        )
        
        # Временная последовательность
        if 'timestamp' in valid_temp_data.columns:
            try:
                valid_temp_data['datetime'] = pd.to_datetime(valid_temp_data['timestamp'])
                fig.add_trace(
                    go.Scatter(x=valid_temp_data['datetime'], 
                             y=valid_temp_data['mean_temp'],
                             mode='lines+markers',
                             name='Температура во времени'),
                    row=1, col=2
                )
            except:
                pass
        
        # Географическая карта
        gps_data = valid_temp_data[valid_temp_data['latitude'].notna() & valid_temp_data['longitude'].notna()]
        if len(gps_data) > 0:
            fig.add_trace(
                go.Scattermapbox(
                    lat=gps_data['latitude'],
                    lon=gps_data['longitude'],
                    mode='markers',
                    marker=dict(
                        size=10,
                        color=gps_data['mean_temp'],
                        colorscale='RdYlBu_r',
                        showscale=True,
                        colorbar=dict(title="Температура (°C)")
                    ),
                    text=gps_data['filename'],
                    hovertemplate='<b>%{text}</b><br>Температура: %{marker.color:.1f}°C<extra></extra>'
                ),
                row=2, col=1
            )
            
            fig.update_layout(
                mapbox=dict(
                    style="open-street-map",
                    center=dict(lat=gps_data['latitude'].mean(), 
                              lon=gps_data['longitude'].mean()),
                    zoom=10
                ),
                mapbox_accesstoken="your-token-here"  # Можно использовать и без токена
            )
        
        # Таблица статистики
        stats = {
            'Метрика': ['Количество точек', 'Мин. темп.', 'Макс. темп.', 'Средняя темп.', 
                       'Медиана', 'Стд. откл.'],
            'Значение': [
                len(valid_temp_data),
                f"{valid_temp_data['mean_temp'].min():.2f}°C",
                f"{valid_temp_data['mean_temp'].max():.2f}°C",
                f"{valid_temp_data['mean_temp'].mean():.2f}°C",
                f"{valid_temp_data['mean_temp'].median():.2f}°C",
                f"{valid_temp_data['mean_temp'].std():.2f}°C"
            ]
        }
        
        fig.add_trace(
            go.Table(
                header=dict(values=list(stats.keys()), fill_color='paleturquoise'),
                cells=dict(values=list(stats.values()), fill_color='lavender')
            ),
            row=2, col=2
        )
        
        # Обновляем макет
        fig.update_layout(
            title_text="📊 Статистика термального анализа",
            showlegend=True,
            height=1000
        )
        
        # Сохраняем
        fig.write_html(output_path)
        print(f"Statistika sohranena: {output_path}")
        
        return output_path
    
    def open_map_in_browser(self, map_path: str = "thermal_map.html"):
        """Открывает карту в браузере"""
        import os
        abs_path = os.path.abspath(map_path)
        print(f"🌐 Открываю карту в браузере: file://{abs_path}")
        webbrowser.open(f"file://{abs_path}")


def main():
    """Основная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Thermal Data Visualizer')
    parser.add_argument('--csv', type=str, default='thermal_analysis.csv',
                       help='CSV файл с данными')
    parser.add_argument('--map', type=str, default='thermal_map.html',
                       help='Файл для интерактивной карты')
    parser.add_argument('--stats', type=str, default='thermal_stats.html',
                       help='Файл для статистики')
    parser.add_argument('--open', action='store_true',
                       help='Открыть карту в браузере')
    
    args = parser.parse_args()
    
    visualizer = ThermalVisualizer(args.csv)
    
    # Создаем карту
    map_path = visualizer.create_interactive_map(args.map)
    
    # Создаем статистику
    visualizer.create_statistics_chart(args.stats)
    
    # Открываем в браузере
    if args.open and map_path:
        visualizer.open_map_in_browser(map_path)
    
    print("\nVizualizaciya zavershena!")


if __name__ == "__main__":
    main()


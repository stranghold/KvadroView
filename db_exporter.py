"""
Database Exporter - Экспорт термальных данных в базу данных
Поддержка внешних БД и работы со слоями
"""

import psycopg2
from psycopg2 import pool
from psycopg2.extras import execute_batch
import pandas as pd
from typing import List, Dict, Optional
from tqdm import tqdm
import json


class ThermalDatabaseExporter:
    """Класс для экспорта термальных данных в базу данных"""
    
    def __init__(self, connection_string: str = None, **kwargs):
        """
        Инициализация подключения к базе данных
        
        Args:
            connection_string: PostgreSQL connection string
            Или отдельные параметры через kwargs:
                host, port, database, user, password
        """
        if connection_string:
            self.conn_string = connection_string
        else:
            self.conn_string = self._build_conn_string(**kwargs)
        
        self.pool = None
        
    def _build_conn_string(self, **kwargs) -> str:
        """Создает connection string из параметров"""
        host = kwargs.get('host', 'localhost')
        port = kwargs.get('port', 5432)
        database = kwargs.get('database', 'thermal_db')
        user = kwargs.get('user', 'postgres')
        password = kwargs.get('password', 'postgres')
        
        return f"host={host} port={port} dbname={database} user={user} password={password}"
    
    def connect(self):
        """Подключается к базе данных"""
        try:
            self.pool = psycopg2.pool.ThreadedConnectionPool(
                1, 10, self.conn_string
            )
            conn = self.pool.getconn()
            conn.close()
            self.pool.putconn(conn)
            print("[OK] Подключение к БД установлено")
            return True
        except psycopg2.Error as e:
            print(f"[ERROR] Ошибка подключения: {e}")
            return False
    
    def create_tables_if_not_exists(self):
        """Создает таблицы если их нет"""
        create_sql = """
        -- Таблица для хранения точек термальных слоев
        CREATE TABLE IF NOT EXISTS thermal_points (
            id SERIAL PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            filepath TEXT NOT NULL,
            timestamp TIMESTAMP,
            pixel_x INTEGER NOT NULL,
            pixel_y INTEGER NOT NULL,
            temperature DOUBLE PRECISION NOT NULL,
            latitude DOUBLE PRECISION NOT NULL,
            longitude DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        -- Индексы для оптимизации
        CREATE INDEX IF NOT EXISTS idx_thermal_points_gps 
        ON thermal_points USING GIST (
            POINT(longitude, latitude)
        );
        
        CREATE INDEX IF NOT EXISTS idx_thermal_points_temp 
        ON thermal_points(temperature DESC);
        
        CREATE INDEX IF NOT EXISTS idx_thermal_points_filename 
        ON thermal_points(filename);
        
        CREATE INDEX IF NOT EXISTS idx_thermal_points_timestamp 
        ON thermal_points(timestamp);
        
        -- Таблица для агрегированных измерений
        CREATE TABLE IF NOT EXISTS thermal_measurements_summary (
            id SERIAL PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            filepath TEXT NOT NULL,
            timestamp TIMESTAMP,
            center_latitude DOUBLE PRECISION,
            center_longitude DOUBLE PRECISION,
            total_points INTEGER,
            min_temp DOUBLE PRECISION,
            max_temp DOUBLE PRECISION,
            mean_temp DOUBLE PRECISION,
            median_temp DOUBLE PRECISION,
            std_temp DOUBLE PRECISION,
            hot_points_count INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_measurements_center_gps 
        ON thermal_measurements_summary USING GIST (
            POINT(center_longitude, center_latitude)
        );
        """
        
        try:
            conn = self.pool.getconn()
            cur = conn.cursor()
            cur.execute(create_sql)
            conn.commit()
            cur.close()
            self.pool.putconn(conn)
            print("[OK] Таблицы созданы")
            return True
        except psycopg2.Error as e:
            print(f"[ERROR] Ошибка создания таблиц: {e}")
            return False
    
    def export_layer_points(self, df: pd.DataFrame, batch_size: int = 1000) -> int:
        """
        Экспортирует точки термального слоя в БД
        
        Args:
            df: DataFrame с колонками: filename, filepath, timestamp, 
                pixel_x, pixel_y, temperature, latitude, longitude
            batch_size: Размер батча для вставки
        """
        if len(df) == 0:
            return 0
        
        insert_sql = """
        INSERT INTO thermal_points 
        (filename, filepath, timestamp, pixel_x, pixel_y, temperature, latitude, longitude)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        # Подготавливаем данные
        records = []
        for _, row in df.iterrows():
            records.append((
                str(row.get('filename', '')),
                str(row.get('filepath', '')),
                row.get('timestamp', None),
                int(row.get('pixel_x', 0)),
                int(row.get('pixel_y', 0)),
                float(row.get('temperature', 0)),
                float(row.get('latitude', 0)),
                float(row.get('longitude', 0))
            ))
        
        # Вставляем батчами
        try:
            conn = self.pool.getconn()
            cur = conn.cursor()
            
            total_inserted = 0
            for i in tqdm(range(0, len(records), batch_size), desc="Экспорт в БД"):
                batch = records[i:i+batch_size]
                execute_batch(cur, insert_sql, batch, page_size=batch_size)
                conn.commit()
                total_inserted += len(batch)
            
            cur.close()
            self.pool.putconn(conn)
            
            print(f"[OK] Экспортировано {total_inserted} точек в БД")
            return total_inserted
            
        except psycopg2.Error as e:
            print(f"[ERROR] Ошибка экспорта: {e}")
            return 0
    
    def export_summary(self, summary_data: Dict) -> bool:
        """Экспортирует агрегированную сводку измерений"""
        insert_sql = """
        INSERT INTO thermal_measurements_summary
        (filename, filepath, timestamp, center_latitude, center_longitude,
         total_points, min_temp, max_temp, mean_temp, median_temp, std_temp, hot_points_count)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        try:
            conn = self.pool.getconn()
            cur = conn.cursor()
            
            cur.execute(insert_sql, (
                summary_data.get('filename', ''),
                summary_data.get('filepath', ''),
                summary_data.get('timestamp', None),
                summary_data.get('center_latitude', None),
                summary_data.get('center_longitude', None),
                summary_data.get('total_points', 0),
                summary_data.get('min_temp', None),
                summary_data.get('max_temp', None),
                summary_data.get('mean_temp', None),
                summary_data.get('median_temp', None),
                summary_data.get('std_temp', None),
                summary_data.get('hot_points_count', 0)
            ))
            
            conn.commit()
            cur.close()
            self.pool.putconn(conn)
            
            print("[OK] Сводка экспортирована")
            return True
            
        except psycopg2.Error as e:
            print(f"[ERROR] Ошибка экспорта сводки: {e}")
            return False
    
    def get_hot_spots_from_db(self, min_temp: float = None, limit: int = 1000) -> pd.DataFrame:
        """Получает горячие точки из БД"""
        query = """
        SELECT * FROM thermal_points
        """
        params = []
        
        if min_temp is not None:
            query += " WHERE temperature >= %s"
            params.append(min_temp)
        
        query += " ORDER BY temperature DESC LIMIT %s"
        params.append(limit)
        
        try:
            conn = self.pool.getconn()
            df = pd.read_sql_query(query, conn, params=params)
            self.pool.putconn(conn)
            return df
        except psycopg2.Error as e:
            print(f"[ERROR] Ошибка чтения из БД: {e}")
            return pd.DataFrame()
    
    def export_from_csv(self, csv_path: str, batch_size: int = 1000) -> int:
        """Импортирует данные из CSV в БД"""
        df = pd.read_csv(csv_path)
        return self.export_layer_points(df, batch_size=batch_size)
    
    def close(self):
        """Закрывает подключения"""
        if self.pool:
            self.pool.closeall()
            print("[OK] Соединение с БД закрыто")
    
    def __enter__(self):
        self.connect()
        self.create_tables_if_not_exists()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


if __name__ == "__main__":
    # Пример использования
    print("Тестирование экспорта в БД...")
    
    # Подключение к БД
    exporter = ThermalDatabaseExporter(
        host="localhost",
        database="thermal_db",
        user="postgres",
        password="postgres"
    )
    
    exporter.connect()
    exporter.create_tables_if_not_exists()
    
    # Тестовые данные
    test_data = pd.DataFrame({
        'filename': ['test_001.jpg'],
        'filepath': ['/path/to/test.jpg'],
        'timestamp': ['2025-10-21 10:00:00'],
        'pixel_x': [100, 200, 300],
        'pixel_y': [100, 200, 300],
        'temperature': [25.5, 30.2, 28.1],
        'latitude': [55.7558, 55.7559, 55.7560],
        'longitude': [37.6173, 37.6174, 37.6175]
    })
    
    # Экспорт
    count = exporter.export_layer_points(test_data)
    print(f"Экспортировано {count} точек")
    
    exporter.close()

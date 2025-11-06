"""
Database Module for Thermal Data Storage
Модуль для работы с базой данных PostgreSQL
Сохранение и извлечение термальных данных
"""

import psycopg2
from psycopg2 import pool
from psycopg2.extras import execute_batch
from typing import List, Dict, Optional
from datetime import datetime
import pandas as pd
from contextlib import contextmanager
import json


class ThermalDatabase:
    """Класс для работы с базой данных термальных данных"""
    
    def __init__(self, 
                 host: str = "localhost",
                 port: int = 5432,
                 database: str = "thermal_db",
                 user: str = "postgres",
                 password: str = "postgres"):
        """
        Инициализация подключения к базе данных
        
        Args:
            host: Хост базы данных
            port: Порт базы данных
            database: Имя базы данных
            user: Имя пользователя
            password: Пароль
        """
        self.db_config = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        
        self.connection_pool = None
        
    def connect(self):
        """Создает пул подключений"""
        try:
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                1, 10, **self.db_config
            )
            print("✓ Подключение к базе данных установлено")
            return True
        except psycopg2.Error as e:
            print(f"✗ Ошибка подключения к БД: {e}")
            return False
    
    @contextmanager
    def get_connection(self):
        """Контекстный менеджер для получения подключения"""
        conn = self.connection_pool.getconn()
        try:
            yield conn
        finally:
            self.connection_pool.putconn(conn)
    
    def create_tables(self):
        """Создает таблицы для хранения термальных данных"""
        create_sql = """
        -- Основная таблица термальных измерений
        CREATE TABLE IF NOT EXISTS thermal_measurements (
            id SERIAL PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            filepath TEXT NOT NULL,
            timestamp TIMESTAMP,
            latitude DOUBLE PRECISION,
            longitude DOUBLE PRECISION,
            
            -- Температурные данные
            min_temp DOUBLE PRECISION,
            max_temp DOUBLE PRECISION,
            mean_temp DOUBLE PRECISION,
            median_temp DOUBLE PRECISION,
            std_temp DOUBLE PRECISION,
            
            -- Дополнительная информация
            image_shape JSONB,
            hot_spots JSONB,
            
            -- Metadata
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        -- Индекс для быстрого поиска по координатам
        CREATE INDEX IF NOT EXISTS idx_thermal_gps 
        ON thermal_measurements USING GIST (
            POINT(longitude, latitude)
        );
        
        -- Индекс для поиска по времени
        CREATE INDEX IF NOT EXISTS idx_thermal_timestamp 
        ON thermal_measurements(timestamp);
        
        -- Индекс для температуры
        CREATE INDEX IF NOT EXISTS idx_thermal_mean_temp 
        ON thermal_measurements(mean_temp);
        
        -- Таблица для хранения отдельных горячих точек
        CREATE TABLE IF NOT EXISTS hot_spots (
            id SERIAL PRIMARY KEY,
            measurement_id INTEGER REFERENCES thermal_measurements(id),
            x INTEGER NOT NULL,
            y INTEGER NOT NULL,
            temperature DOUBLE PRECISION NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        -- Индекс для поиска горячих точек по температуре
        CREATE INDEX IF NOT EXISTS idx_hot_spots_temp 
        ON hot_spots(temperature DESC);
        """
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(create_sql)
                    conn.commit()
                    print("✓ Таблицы созданы успешно")
                    return True
        except psycopg2.Error as e:
            print(f"✗ Ошибка создания таблиц: {e}")
            return False
    
    def insert_measurement(self, data: Dict) -> Optional[int]:
        """
        Вставляет одну запись измерения
        
        Args:
            data: Словарь с данными измерения
            
        Returns:
            ID вставленной записи или None
        """
        insert_sql = """
        INSERT INTO thermal_measurements (
            filename, filepath, timestamp, latitude, longitude,
            min_temp, max_temp, mean_temp, median_temp, std_temp,
            image_shape, hot_spots
        ) VALUES (
            %(filename)s, %(filepath)s, %(timestamp)s, 
            %(latitude)s, %(longitude)s,
            %(min_temp)s, %(max_temp)s, %(mean_temp)s, 
            %(median_temp)s, %(std_temp)s,
            %(image_shape)s, %(hot_spots)s
        ) RETURNING id
        """
        
        # Подготовка данных
        record = {
            'filename': data.get('filename', ''),
            'filepath': data.get('filepath', ''),
            'timestamp': self._parse_timestamp(data.get('timestamp')),
            'latitude': data.get('latitude'),
            'longitude': data.get('longitude'),
            'min_temp': data.get('min_temp'),
            'max_temp': data.get('max_temp'),
            'mean_temp': data.get('mean_temp'),
            'median_temp': data.get('median_temp'),
            'std_temp': data.get('std_temp'),
            'image_shape': json.dumps(data.get('shape', [])),
            'hot_spots': json.dumps(data.get('hot_spots', []))
        }
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(insert_sql, record)
                    measurement_id = cur.fetchone()[0]
                    conn.commit()
                    return measurement_id
        except psycopg2.Error as e:
            print(f"✗ Ошибка вставки данных: {e}")
            return None
    
    def bulk_insert_measurements(self, data_list: List[Dict]) -> int:
        """
        Массовая вставка измерений
        
        Args:
            data_list: Список словарей с данными измерений
            
        Returns:
            Количество вставленных записей
        """
        if not data_list:
            return 0
        
        insert_sql = """
        INSERT INTO thermal_measurements (
            filename, filepath, timestamp, latitude, longitude,
            min_temp, max_temp, mean_temp, median_temp, std_temp,
            image_shape, hot_spots
        ) VALUES (
            %(filename)s, %(filepath)s, %(timestamp)s, 
            %(latitude)s, %(longitude)s,
            %(min_temp)s, %(max_temp)s, %(mean_temp)s, 
            %(median_temp)s, %(std_temp)s,
            %(image_shape)s, %(hot_spots)s
        )
        """
        
        # Подготовка данных
        records = []
        for data in data_list:
            record = {
                'filename': data.get('filename', ''),
                'filepath': data.get('filepath', ''),
                'timestamp': self._parse_timestamp(data.get('timestamp')),
                'latitude': data.get('latitude'),
                'longitude': data.get('longitude'),
                'min_temp': data.get('min_temp'),
                'max_temp': data.get('max_temp'),
                'mean_temp': data.get('mean_temp'),
                'median_temp': data.get('median_temp'),
                'std_temp': data.get('std_temp'),
                'image_shape': json.dumps(data.get('shape', [])),
                'hot_spots': json.dumps(data.get('hot_spots', []))
            }
            records.append(record)
        
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    execute_batch(cur, insert_sql, records, page_size=100)
                    conn.commit()
                    print(f"✓ Вставлено {len(records)} записей в БД")
                    return len(records)
        except psycopg2.Error as e:
            print(f"✗ Ошибка массовой вставки: {e}")
            return 0
    
    def get_all_measurements(self, limit: int = 1000) -> pd.DataFrame:
        """Получает все измерения из БД"""
        query = """
        SELECT * FROM thermal_measurements 
        ORDER BY timestamp DESC 
        LIMIT %s
        """
        
        conn = None
        try:
            conn = self.connection_pool.getconn()
            df = pd.read_sql_query(query, conn, params=[limit])
            return df
        except psycopg2.Error as e:
            print(f"✗ Ошибка чтения из БД: {e}")
            return pd.DataFrame()
        finally:
            if conn and self.connection_pool:
                self.connection_pool.putconn(conn)
    
    def get_measurements_by_bbox(self, 
                                 min_lat: float, max_lat: float,
                                 min_lon: float, max_lon: float) -> pd.DataFrame:
        """Получает измерения в заданной области"""
        query = """
        SELECT * FROM thermal_measurements 
        WHERE latitude BETWEEN %s AND %s
        AND longitude BETWEEN %s AND %s
        ORDER BY timestamp DESC
        """
        
        try:
            conn = self.connection_pool.getconn()
            df = pd.read_sql_query(query, conn, params=[min_lat, max_lat, min_lon, max_lon])
            self.connection_pool.putconn(conn)
            return df
        except psycopg2.Error as e:
            print(f"✗ Ошибка чтения из БД: {e}")
            return pd.DataFrame()
    
    def get_hottest_spots(self, limit: int = 10) -> pd.DataFrame:
        """Получает самые горячие точки"""
        query = """
        SELECT filename, latitude, longitude, mean_temp, max_temp
        FROM thermal_measurements 
        WHERE mean_temp IS NOT NULL
        ORDER BY mean_temp DESC 
        LIMIT %s
        """
        
        conn = None
        try:
            conn = self.connection_pool.getconn()
            df = pd.read_sql_query(query, conn, params=[limit])
            return df
        except psycopg2.Error as e:
            print(f"✗ Ошибка чтения из БД: {e}")
            return pd.DataFrame()
        finally:
            if conn and self.connection_pool:
                self.connection_pool.putconn(conn)
    
    def export_to_csv(self, output_file: str = "thermal_export.csv", limit: int = 10000) -> bool:
        """Экспортирует данные из БД в CSV"""
        try:
            df = self.get_all_measurements(limit=limit)
            df.to_csv(output_file, index=False, encoding='utf-8-sig')
            print(f"✓ Данные экспортированы в {output_file}")
            return True
        except Exception as e:
            print(f"✗ Ошибка экспорта: {e}")
            return False
    
    def _parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """Парсит timestamp строку в datetime объект"""
        if not timestamp_str:
            return None
        
        try:
            return datetime.strptime(timestamp_str[:19], '%Y:%m:%d %H:%M:%S')
        except:
            return None
    
    def close(self):
        """Закрывает пул подключений"""
        if self.connection_pool:
            self.connection_pool.closeall()
            print("✓ Соединение с БД закрыто")
    
    def __enter__(self):
        """Контекстный менеджер вход"""
        self.connect()
        self.create_tables()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Контекстный менеджер выход"""
        self.close()


if __name__ == "__main__":
    # Тест работы с БД
    print("Тестирование модуля базы данных...")
    
    # Создаем экземпляр
    db = ThermalDatabase(
        host="localhost",
        database="thermal_db",
        user="postgres",
        password="postgres"
    )
    
    # Контекстный менеджер
    with db as database:
        print("✓ БД подключена и готова к работе")
        
        # Тестовые данные
        test_data = {
            'filename': 'DJI_TEST_001_T.JPG',
            'filepath': '/path/to/test.jpg',
            'timestamp': '2025:10:21 10:32:03',
            'latitude': 55.7558,
            'longitude': 37.6173,
            'min_temp': 15.5,
            'max_temp': 25.3,
            'mean_temp': 20.2,
            'median_temp': 20.0,
            'std_temp': 2.1,
            'shape': [512, 640],
            'hot_spots': [{'x': 100, 'y': 200, 'temperature': 25.3}]
        }
        
        # Вставляем тестовые данные
        measurement_id = database.insert_measurement(test_data)
        print(f"✓ Тестовая запись вставлена с ID: {measurement_id}")
        
        # Читаем данные
        df = database.get_all_measurements(limit=10)
        print(f"✓ Прочитано записей: {len(df)}")

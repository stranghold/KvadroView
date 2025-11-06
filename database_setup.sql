-- SQL скрипт для создания базы данных термальных измерений
-- PostgreSQL Database Setup для KvadroView Thermal Analysis System

-- Создаем базу данных
CREATE DATABASE thermal_db;

-- Подключаемся к базе данных
\c thermal_db;

-- Создаем расширение для работы с координатами
CREATE EXTENSION IF NOT EXISTS postgis;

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

-- Индексы для оптимизации запросов
CREATE INDEX IF NOT EXISTS idx_thermal_gps ON thermal_measurements USING GIST (
    POINT(longitude, latitude)
);

CREATE INDEX IF NOT EXISTS idx_thermal_timestamp ON thermal_measurements(timestamp);
CREATE INDEX IF NOT EXISTS idx_thermal_filename ON thermal_measurements(filename);
CREATE INDEX IF NOT EXISTS idx_thermal_mean_temp ON thermal_measurements(mean_temp DESC);

-- Таблица для хранения отдельных горячих точек
CREATE TABLE IF NOT EXISTS hot_spots (
    id SERIAL PRIMARY KEY,
    measurement_id INTEGER REFERENCES thermal_measurements(id) ON DELETE CASCADE,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    temperature DOUBLE PRECISION NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индексы для hot_spots
CREATE INDEX IF NOT EXISTS idx_hot_spots_temp ON hot_spots(temperature DESC);
CREATE INDEX IF NOT EXISTS idx_hot_spots_measurement ON hot_spots(measurement_id);

-- Функция для автоматического обновления updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Триггер для автоматического обновления updated_at
CREATE TRIGGER update_thermal_measurements_updated_at 
    BEFORE UPDATE ON thermal_measurements
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Представление для статистики
CREATE OR REPLACE VIEW thermal_statistics AS
SELECT 
    COUNT(*) as total_measurements,
    COUNT(DISTINCT timestamp::date) as total_days,
    MIN(min_temp) as global_min_temp,
    MAX(max_temp) as global_max_temp,
    AVG(mean_temp) as global_avg_temp,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY mean_temp) as global_median_temp,
    STDDEV(mean_temp) as global_std_temp
FROM thermal_measurements
WHERE mean_temp IS NOT NULL;

-- Представление для топ горячих точек
CREATE OR REPLACE VIEW hottest_spots AS
SELECT 
    filename,
    latitude,
    longitude,
    mean_temp,
    max_temp,
    timestamp
FROM thermal_measurements
WHERE mean_temp IS NOT NULL
ORDER BY mean_temp DESC
LIMIT 100;

-- Функция для получения статистики по области
CREATE OR REPLACE FUNCTION get_area_statistics(
    p_min_lat DOUBLE PRECISION,
    p_max_lat DOUBLE PRECISION,
    p_min_lon DOUBLE PRECISION,
    p_max_lon DOUBLE PRECISION
)
RETURNS TABLE (
    count BIGINT,
    min_temp DOUBLE PRECISION,
    max_temp DOUBLE PRECISION,
    avg_temp DOUBLE PRECISION,
    median_temp DOUBLE PRECISION
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        COUNT(*) as count,
        MIN(tm.mean_temp) as min_temp,
        MAX(tm.mean_temp) as max_temp,
        AVG(tm.mean_temp) as avg_temp,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY tm.mean_temp) as median_temp
    FROM thermal_measurements tm
    WHERE tm.latitude BETWEEN p_min_lat AND p_max_lat
      AND tm.longitude BETWEEN p_min_lon AND p_max_lon
      AND tm.mean_temp IS NOT NULL;
END;
$$ LANGUAGE plpgsql;

-- Комментарии к таблицам
COMMENT ON TABLE thermal_measurements IS 'Основная таблица для хранения термальных измерений с DJI Mavic 3T';
COMMENT ON TABLE hot_spots IS 'Таблица для хранения отдельных горячих точек в изображениях';
COMMENT ON VIEW thermal_statistics IS 'Общая статистика по всем термальным измерениям';
COMMENT ON VIEW hottest_spots IS 'ТОП 100 самых горячих точек';

# Работа с термальными слоями - KvadroView

## Обзор

Система для извлечения **термальных слоев** - температурных данных по каждой точке изображения с GPS координатами и последующего экспорта в базу данных.

## Основные возможности

### ✅ Извлечение термальных слоев
- Получение температуры для каждой точки изображения
- Геокодирование каждой точки (latitude, longitude)
- Подвыборка для оптимизации размера данных
- Поиск горячих областей

### ✅ Интеграция с базой данных
- Экспорт в PostgreSQL (внешняя БД)
- Массовая вставка данных
- Индексы для быстрого поиска
- Геопространственные запросы

### ✅ Анализ данных
- Статистика температур
- Нахождение экстремальных значений
- Фильтрация по порогу температуры

## Установка

```bash
pip install -r requirements.txt
```

## Использование

### 1. Анализ одного изображения

```bash
# Без экспорта в БД
python analyze_thermal_layers.py --image "УМПШ new термо/DJI_20251021103203_0001_T.JPG" --output layer_single.csv

# С экспортом в БД
python analyze_thermal_layers.py --image "УМПШ new термо/DJI_20251021103203_0001_T.JPG" --output layer_single.csv --db --db-name thermal_db
```

### 2. Анализ директории с изображениями

```bash
# Обработка всех изображений в директории
python analyze_thermal_layers.py --dir "УМПШ new термо" --output layers_all.csv --sample 20

# С экспортом в БД
python analyze_thermal_layers.py --dir "УМПШ new термо" --output layers_all.csv --db --db-host localhost --db-name thermal_db
```

### 3. Экспорт существующего CSV в БД

```bash
python analyze_thermal_layers.py --import-csv thermal_layers.csv --db --db-name thermal_db
```

## Параметры командной строки

| Параметр | Описание | По умолчанию |
|----------|----------|-------------|
| `--image` | Путь к одному термальному изображению | - |
| `--dir` | Директория с термальными изображениями | "УМПШ new термо" |
| `--output` | Выходной CSV файл | "thermal_layers.csv" |
| `--sample` | Кратность выборки пикселей | 20 |
| `--db` | Экспортировать в базу данных | - |
| `--db-host` | Хост базы данных | localhost |
| `--db-port` | Порт базы данных | 5432 |
| `--db-name` | Имя базы данных | thermal_db |
| `--db-user` | Пользователь БД | postgres |
| `--db-password` | Пароль БД | postgres |
| `--import-csv` | Импортировать существующий CSV в БД | - |

## Структура данных

### CSV файл термального слоя

Каждая строка содержит данные об одной точке изображения:

| Колонка | Описание |
|---------|----------|
| `pixel_x` | Координата X пикселя в изображении |
| `pixel_y` | Координата Y пикселя в изображении |
| `temperature` | Температура в точке (°C) |
| `latitude` | Широта GPS координаты |
| `longitude` | Долгота GPS координаты |
| `filename` | Имя исходного файла |
| `filepath` | Полный путь к файлу |

### База данных PostgreSQL

#### Таблица `thermal_points`

Основная таблица для хранения точек термальных слоев:

```sql
CREATE TABLE thermal_points (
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
```

**Индексы:**
- `idx_thermal_points_gps` - геопространственный индекс
- `idx_thermal_points_temp` - индекс по температуре
- `idx_thermal_points_filename` - индекс по имени файла

## Программное использование

### Пример 1: Извлечение слоя из одного изображения

```python
from thermal_layer_extractor import ThermalLayerExtractor
from pathlib import Path

extractor = ThermalLayerExtractor()

# Извлекаем слой с подвыборкой
image = Path("DJI_20251021103203_0001_T.JPG")
df = extractor.extract_sampled_layer(image, sample_rate=20)

print(f"Извлечено точек: {len(df)}")
print(df.head())
```

### Пример 2: Поиск горячих областей

```python
from thermal_layer_extractor import ThermalLayerExtractor

extractor = ThermalLayerExtractor()

# Извлекаем только горячие точки (порог 90 перцентиль)
image = Path("DJI_20251021103203_0001_T.JPG")
hot_df = extractor.extract_hot_areas(image, threshold=None)

print(f"Горячих точек: {len(hot_df)}")
print(hot_df[['pixel_x', 'pixel_y', 'temperature', 'latitude', 'longitude']])
```

### Пример 3: Экспорт в БД

```python
from thermal_layer_extractor import ThermalLayerExtractor
from db_exporter import ThermalDatabaseExporter

# Извлекаем слой
extractor = ThermalLayerExtractor()
df = extractor.extract_sampled_layer("DJI_20251021103203_0001_T.JPG")

# Экспортируем в БД
exporter = ThermalDatabaseExporter(
    host="localhost",
    database="thermal_db",
    user="postgres",
    password="postgres"
)
exporter.connect()
exporter.create_tables_if_not_exists()

count = exporter.export_layer_points(df)
print(f"Экспортировано {count} точек")

exporter.close()
```

### Пример 4: Работа с БД напрямую

```python
from db_exporter import ThermalDatabaseExporter

# Подключаемся к БД
exporter = ThermalDatabaseExporter(
    host="10.108.8.248",  # IP внешней БД
    port=5432,
    database="thermal_db",
    user="postgres",
    password="password"
)

exporter.connect()
exporter.create_tables_if_not_exists()

# Импорт из CSV
count = exporter.export_from_csv("thermal_layers.csv")
print(f"Импортировано {count} точек")

# Получаем горячие точки
hot_spots = exporter.get_hot_spots_from_db(min_temp=30.0, limit=100)
print(f"Найдено {len(hot_spots)} горячих точек")

exporter.close()
```

## Производительность

### Рекомендации по `sample_rate`

- **sample_rate=1** - Все пиксели (~320,000 точек на изображение)
  - Полные данные
  - Большой размер файла
  - Долгая обработка
  
- **sample_rate=10** - Каждый 10-й пиксель (~32,000 точек)
  - Баланс детализации и размера
  - Подходит для большинства задач
  
- **sample_rate=20** - Каждый 20-й пиксель (~16,000 точек) (рекомендуется)
  - Быстрая обработка
  - Умеренный размер
  - Достаточная детализация

- **sample_rate=50** - Каждый 50-й пиксель (~6,400 точек)
  - Быстрая обработка
  - Маленький размер
  - Низкая детализация

## Подключение к внешней БД

### Пример подключения

```bash
python analyze_thermal_layers.py \
  --dir "УМПШ new термо" \
  --output layers.csv \
  --db \
  --db-host 10.108.8.248 \
  --db-port 5432 \
  --db-name thermal_db \
  --db-user postgres \
  --db-password your_password
```

### Python код

```python
from db_exporter import ThermalDatabaseExporter

# Внешняя БД
exporter = ThermalDatabaseExporter(
    host="10.108.8.248",
    port=5432,
    database="thermal_db",
    user="postgres",
    password="password"
)
```

## Геокодирование

Система автоматически вычисляет GPS координаты для каждой точки на основе:

1. **GPS координат центра изображения** из EXIF
2. **Высоты полета** из EXIF (или по умолчанию 100м)
3. **Поля зрения камеры** DJI Mavic 3T (55°)
4. **Билинейной интерполяции** для каждой точки

## Запросы к БД

### Получить все точки с температурой > 30°C

```sql
SELECT * FROM thermal_points 
WHERE temperature > 30.0 
ORDER BY temperature DESC;
```

### Получить горячие точки в области

```sql
SELECT * FROM thermal_points 
WHERE latitude BETWEEN 55.75 AND 55.76
  AND longitude BETWEEN 37.61 AND 37.62
  AND temperature > 35.0;
```

### Статистика по файлам

```sql
SELECT 
    filename,
    COUNT(*) as points_count,
    AVG(temperature) as avg_temp,
    MAX(temperature) as max_temp,
    MIN(temperature) as min_temp
FROM thermal_points
GROUP BY filename
ORDER BY avg_temp DESC;
```

## Примеры использования

### Анализ конкретного изображения

```bash
# Извлекаем полный слой
python analyze_thermal_layers.py --image "DJI_001_T.JPG" --output layer.csv --sample 1

# Только горячие точки в БД
python analyze_thermal_layers.py --image "DJI_001_T.JPG" --output hot.csv --sample 5 --db
```

### Массовая обработка

```bash
# Обработать всю директорию и загрузить в БД
python analyze_thermal_layers.py \
  --dir "УМПШ new термо" \
  --output all_layers.csv \
  --sample 20 \
  --db \
  --db-host 10.108.8.248 \
  --db-name thermal_db
```

## Отладка

### Проверка подключения к БД

```python
from db_exporter import ThermalDatabaseExporter

exporter = ThermalDatabaseExporter(host="localhost", database="thermal_db")
if exporter.connect():
    print("Подключение успешно")
else:
    print("Ошибка подключения")
```

## Примечания

- Система автоматически обрабатывает координаты и вычисляет геокодирование
- Рекомендуется использовать `sample_rate` для оптимизации размера данных
- База данных создается автоматически при первом подключении
- Все данные о точках сохраняются с полной геопривязкой

## Техническая информация

- Формат изображений: DJI radiometric JPEG
- Разрешение термальной камеры: 640×512 пикселей
- Диапазон температуры: -40°C до 400°C
- Точность геокодирования: ~1-3 метра (зависит от высоты полета)

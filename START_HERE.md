# 🚀 KvadroView - Быстрый старт

## Что сделано

✅ **Установлены все зависимости**  
✅ **Создана система извлечения термальных слоев**  
✅ **Подключение к внешней БД**  
✅ **Извлечение температуры по координатам каждой точки**

## Быстрый старт

### 1. Анализ одного изображения с экспортом в БД

```bash
python analyze_thermal_layers.py \
  --image "УМПШ new термо/DJI_20251021103203_0001_T.JPG" \
  --output layer.csv \
  --sample 20 \
  --db \
  --db-host localhost \
  --db-name thermal_db \
  --db-user postgres \
  --db-password postgres
```

### 2. Анализ всей директории и экспорт в БД

```bash
python analyze_thermal_layers.py \
  --dir "УМПШ new термо" \
  --output all_layers.csv \
  --sample 20 \
  --db
```

### 3. Экспорт существующего CSV в БД

```bash
python analyze_thermal_layers.py \
  --import-csv thermal_layers.csv \
  --db \
  --db-host 10.108.8.248 \
  --db-name thermal_db
```

## Что получаем

### CSV файл содержит:
- **pixel_x, pixel_y** - координаты пикселя
- **temperature** - температура в этой точке
- **latitude, longitude** - GPS координаты точки
- **filename, filepath** - информация о файле

### База данных содержит:
Таблица `thermal_points` с координатами и температурами всех точек

## Подключение к внешней БД

Задайте параметры подключения:
```bash
--db-host 10.108.8.248   # IP адрес БД
--db-port 5432          # Порт
--db-name thermal_db    # Имя БД
--db-user postgres      # Пользователь
--db-password password  # Пароль
```

## Производительность

- **sample_rate=20** (рекомендуется) - ~16,000 точек на изображение
- **sample_rate=10** - более детально, ~32,000 точек
- **sample_rate=50** - быстрее, ~6,400 точек

## Пример программного использования

```python
from thermal_layer_extractor import ThermalLayerExtractor
from db_exporter import ThermalDatabaseExporter

# Извлекаем слой
extractor = ThermalLayerExtractor()
df = extractor.extract_sampled_layer(
    "DJI_001_T.JPG", 
    sample_rate=20
)

# Экспортируем в БД
exporter = ThermalDatabaseExporter(
    host="10.108.8.248",
    database="thermal_db",
    user="postgres",
    password="password"
)
exporter.connect()
exporter.export_layer_points(df)
```

## Документация

- **THERMAL_LAYERS_README.md** - Полная документация по термальным слоям
- **README.md** - Общая документация системы
- **CHANGELOG.md** - История изменений

## Что дальше?

1. Запустите анализ термальных изображений
2. Экспортируйте данные в БД
3. Используйте SQL запросы для анализа данных
4. Создавайте визуализации на основе данных из БД

---
Создано для работы с DJI Mavic 3T Thermal Analysis

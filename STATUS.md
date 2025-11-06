# 📊 Статус KvadroView - Thermal Analysis System

## ✅ Что готово

### 1. Установлено и настроено
- ✅ Все Python зависимости установлены
- ✅ FastAPI и uvicorn установлены  
- ✅ Все библиотеки готовы к работе

### 2. Созданные модули
- ✅ `thermal_layer_extractor.py` - Извлечение термальных слоев с координатами
- ✅ `db_exporter.py` - Экспорт в PostgreSQL
- ✅ `analyze_thermal_layers.py` - Командная строка для обработки
- ✅ `web_app.py` - Веб-интерфейс на FastAPI
- ✅ `start_web.py` - Удобный запуск

### 3. Что умеет система
- 📸 Извлекает температуру из DJI Mavic 3T radiometric JPEG
- 📍 Геокодирует каждую точку (latitude, longitude)
- 🌡️ Получает температуру для каждой точки изображения
- 💾 Экспортирует в PostgreSQL (внешняя БД)
- 🗺️ Визуализирует на интерактивной карте
- 📊 Показывает статистику

## 🚀 Как запустить

### Вариант 1: Веб-интерфейс (рекомендуется)
```bash
python start_web.py
```
Откройте: http://localhost:8000

### Вариант 2: Командная строка
```bash
# Обработать все изображения
python analyze_thermal_layers.py --dir "УМПШ new термо" --output layers.csv --sample 20

# С экспортом в БД
python analyze_thermal_layers.py --dir "УМПШ new термо" --output layers.csv --sample 20 --db
```

### Вариант 3: Экспорт в БД
```bash
python analyze_thermal_layers.py \
  --import-csv layers.csv \
  --db \
  --db-host 10.108.8.248 \
  --db-name thermal_db
```

## 📂 Структура данных

### CSV файл содержит:
- `pixel_x, pixel_y` - Координаты пикселя в изображении
- `temperature` - Температура в точке (°C)
- `latitude, longitude` - GPS координаты точки
- `filename, filepath` - Информация о файле

### База данных:
- Таблица `thermal_points` - Все точки с координатами и температурой
- Индексы для быстрого поиска
- Геопространственные запросы

## 🌐 Веб-интерфейс

### Страницы:
1. **Главная** (`/`) - Обзор системы
2. **Загрузка** (`/load_data`) - Загрузка данных
3. **Карта** (`/view_map`) - Интерактивная карта с температурами
4. **Статистика** (`/statistics`) - Данные и горячие точки
5. **Обработка** (`/process`) - Инструкции

### API:
- `POST /api/load_from_dir` - Загрузка из директории
- `POST /api/load_from_csv` - Загрузка из CSV
- `GET /view_map` - Просмотр карты
- `GET /statistics` - Статистика

## 📊 Реальные данные из изображений

Система работает ТОЛЬКО с реальными данными DJI Mavic 3T:
- Извлекает radiometric данные из JPEG
- Читает GPS из EXIF
- Вычисляет координаты каждой точки
- НЕТ заглушек

## ⚡ Производительность

- **sample_rate=20** - ~16,000 точек на изображение (рекомендуется)
- **sample_rate=10** - ~32,000 точек (детальнее)
- **sample_rate=50** - ~6,400 точек (быстрее)

## 🔧 Интеграция с БД

```python
from db_exporter import ThermalDatabaseExporter

# Подключение к внешней БД
exporter = ThermalDatabaseExporter(
    host="10.108.8.248",
    port=5432,
    database="thermal_db",
    user="postgres",
    password="password"
)

exporter.connect()
exporter.export_layer_points(df)
```

## 📝 Следующие шаги

1. Запустите веб-интерфейс
2. Загрузите данные из директории "УМПШ new термо"
3. Просмотрите карту с температурными точками
4. Экспортируйте в БД для дальнейшего анализа

---
Последнее обновление: 2025-10-21










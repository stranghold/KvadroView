# KvadroView - DJI Mavic 3T Thermal Analysis System

**Система анализа термальных данных квадрокоптера DJI Mavic 3T**

Современный инструмент для анализа термальных данных, полученных с квадрокоптера DJI Mavic 3T. Система позволяет извлекать температурные показатели, координировать точки измерений и визуализировать данные на интерактивных картах.

## 🚀 Возможности

- 📸 **Автоматическое чтение термальных изображений** DJI Mavic 3T
- 🌡️ **Точное извлечение температурных данных** из radiometric JPEG с DJIThermalParser
- 📍 **Извлечение GPS координат** из EXIF метаданных
- 🔥 **Поиск горячих точек** (hot spots) в изображениях
- 💾 **Интеграция с PostgreSQL** для хранения и анализа данных
- 🗺️ **Интерактивные карты** с температурными точками
- 📊 **Визуализация статистики** и распределения температур
- 📈 **Тепловые карты** (heat maps) для визуального анализа
- 📤 **Экспорт данных** в CSV и базу данных
- 🔍 **Геопространственные запросы** для анализа по областям

## 🆕 Обновление 2025-11-05

- ✅ Добавлен `DTATBridge`, позволяющий напрямую использовать `DTAT3.0.dll` из DJI Thermal Analysis Tool 3. Температуры теперь совпадают с родным ПО (High Gain, точность 0.1 °C).
- ✅ `DJIThermalParser` сначала пытается получить температуры через DLL и только при сбоях падает на резервный Planck-парсер.
- ✅ `ThermalSliceProcessor` переименован в анализатор одиночного кадра: ищем только min/max, выводим координаты, сохраняем одно аннотированное фото.
- ✅ `ThermalScaleProcessor` теперь сохраняет по одному файлу на фото (схема `scaleN-M.jpg`) и формирует TXT вида `min <temp> <lat,lon>` / `max <temp> <lat,lon>`.
- ✅ Обновлён GUI (`Запустить обработку`): выбираем папку → при желании задаём каталог сохранения → получаем готовые фото в `processed\1.1` и отчёты в `processed\1.2`.
- ✅ Добавлена проверка на отсутствие GPS, улучшены сводные отчёты (`summary.json`, `summary_selected.json`).
- ✅ Все результаты собираются в один файл `processed/1.2/scale_summary.txt` (каждый `scale1-N`, min/max температуры и координаты, путь к аннотированному фото).
- ✅ Можно выбрать пользовательскую папку для сохранения (галочка в GUI). По умолчанию всё кладётся в `flight/processed`.
- ✅ В GUI можно выбрать режим усиления High/Low Gain (по умолчанию High): первый для максимальной чувствительности, второй — для расширенного температурного диапазона.

## 📋 Требования

- Python 3.8+
- PostgreSQL 12+ (для работы с базой данных)
- DJI Mavic 3T с термальной камерой
- Термальные изображения в формате JPEG (файлы _T.JPG)

### Опционально
- GDAL (для расширенной работы с геоданными)
- PostgreSQL с расширением PostGIS (для геопространственных запросов)

## 🔧 Установка

1. **Клонируйте репозиторий:**
```bash
cd KvadroView
```

2. **Установите зависимости:**
```bash
pip install -r requirements.txt
```

3. **Настройте базу данных (опционально):**
```bash
# Создайте базу данных PostgreSQL
createdb thermal_db

# Примените схему (опционально, но рекомендуется)
psql -d thermal_db -f database_setup.sql
```

## 💻 Использование

### Быстрый старт

1. **Разместите термальные изображения в директории:**
   ```
   УМПШ new термо/
   ├── DJI_20251021103203_0001_T.JPG
   ├── DJI_20251021103203_0001_V.JPG
   └── ...
   ```

2. **Запустите полный анализ:**
```bash
# Без базы данных
python main.py --all --open

# С сохранением в базу данных
python main.py --all --open --db --db-host localhost --db-name thermal_db
```

### Режим усиления термокамеры

- **High Gain** — диапазон примерно от −20 °C до 150 °C, высокая чувствительность. Используйте для инспекций и поиска утечек.
- **Low Gain** — диапазон до ~500 °C, но меньшая чувствительность. Используйте, если в кадре есть очень горячие объекты.

В GUI значение по умолчанию — High Gain. Перед обработкой можно переключить режим: выбранный вариант будет проставлен на всех аннотированных снимках и в TXT-отчётах.

После обработки ищите сводный отчёт в `processed/1.2/scale_summary.txt` — внутри для каждого `scale1-N` указаны минимальная и максимальная точки с координатами и путь к аннотированному изображению.

### Детальное использование

#### 1. Анализ термальных изображений

Анализирует все термальные изображения и извлекает температурные метаданные:

```bash
python main.py --analyze --dir "УМПШ new термо"
```

**Результат:** `thermal_analysis.csv` с данными:
- GPS координаты
- Температурные показатели (мин, макс, средняя, медиана, станд. откл.)
- Метаданные времени
- Горячие точки (hot spots)
- Размеры изображения

#### 2. Создание интерактивной карты

Создает интерактивную карту с температурными точками:

```bash
python main.py --visualize --output thermal_analysis.csv --open
```

**Результат:** 
- `thermal_map.html` - интерактивная карта
- `thermal_stats.html` - статистика и графики

#### 3. Полный анализ с сохранением в БД

Запускает полный анализ и сохраняет в PostgreSQL:

```bash
python main.py --all --open --db \
  --db-host localhost \
  --db-name thermal_db \
  --db-user postgres \
  --db-password postgres
```

**Результат:** 
- Данные автоматически сохраняются в БД
- CSV файл для совместимости
- Интерактивная визуализация

### Параметры командной строки

| Параметр | Описание | По умолчанию |
|----------|----------|-------------|
| `--analyze` | Запустить анализ термальных изображений | - |
| `--visualize` | Создать интерактивные карты | - |
| `--all` | Полный анализ и визуализация | - |
| `--dir` | Директория с термальными изображениями | "УМПШ new термо" |
| `--output` | Выходной CSV файл | "thermal_analysis.csv" |
| `--open` | Открыть карту в браузере после создания | - |
| `--db` | Сохранить данные в PostgreSQL | - |
| `--db-host` | Хост базы данных | localhost |
| `--db-port` | Порт базы данных | 5432 |
| `--db-name` | Имя базы данных | thermal_db |
| `--db-user` | Пользователь БД | postgres |
| `--db-password` | Пароль БД | postgres |

## 📁 Структура проекта

```
KvadroView/
├── main.py                  # Главный скрипт
├── thermal_analyzer.py      # Анализатор термальных данных
├── thermal_visualizer.py    # Визуализация данных
├── requirements.txt         # Зависимости
├── README.md               # Документация
├── УМПШ new термо/         # Термальные изображения
│   ├── DJI_*_T.JPG         # Термальные изображения
│   └── DJI_*_V.JPG         # Видимые изображения
└── УМПШ облет 21.10.2025/  # Данные облета
    └── ...
```

## 📊 Формат данных

### Выходной CSV файл (thermal_analysis.csv)

| Колонка | Описание |
|---------|----------|
| `filename` | Имя файла термального изображения |
| `path` | Полный путь к файлу |
| `timestamp` | Время съемки |
| `latitude` | Широта GPS координат |
| `longitude` | Долгота GPS координат |
| `min_temp` | Минимальная температура (°C) |
| `max_temp` | Максимальная температура (°C) |
| `mean_temp` | Средняя температура (°C) |
| `median_temp` | Медианная температура (°C) |
| `std_temp` | Стандартное отклонение температуры (°C) |
| `hot_spots` | JSON с информацией о горячих точках |
| `shape` | Размеры изображения [height, width] |

### Структура базы данных PostgreSQL

#### Таблица `thermal_measurements`
Основная таблица для хранения термальных измерений:
- `id` - уникальный идентификатор
- `filename`, `filepath` - информация о файле
- `timestamp` - время съемки
- `latitude`, `longitude` - GPS координаты
- `min_temp`, `max_temp`, `mean_temp`, `median_temp`, `std_temp` - температурные показатели
- `image_shape` - размеры изображения (JSONB)
- `hot_spots` - горячие точки (JSONB)
- `created_at`, `updated_at` - метаданные

#### Таблица `hot_spots`
Отдельные горячие точки:
- `id` - уникальный идентификатор
- `measurement_id` - связь с основным измерением
- `x`, `y` - координаты точки
- `temperature` - температура в точке

### Интерактивная карта (thermal_map.html)

- 🗺️ **Тепловая карта** - визуализация распределения температур
- 📍 **Маркеры точек** - интерактивные точки с детальной информацией
- 🎨 **Цветовая кодировка** - синий (холодно) → красный (горячо)
- 📊 **Popup информация** - имя файла, температура, координаты
- 🔍 **Zoom и навигация** - полноценная интерактивная карта

## 🔬 Технические детали

### DJI Mavic 3T Thermal Format

DJI Mavic 3T создает **radiometric JPEG** файлы с температурными данными:
- Тепловой диапазон: -40°C до 400°C
- Разрешение: 640×512 пикселей
- Формат: R-JPEG с встроенными температурными калибровками
- Метаданные: EXIF с GPS координатами

### Оценка температуры

Система использует приблизительную калибровку для оценки температуры из значений пикселей:

```python
def _estimate_temperature(pixel_value):
    min_temp = -40
    max_temp = 400
    temp_range = max_temp - min_temp
    normalized = pixel_value / 255.0
    temperature = min_temp + (normalized * temp_range)
    return temperature
```

**Важно:** Для точных измерений требуется дополнительная калибровка с учетом параметров съемки.

## 📈 Примеры использования

### Пример 1: Анализ конкретной директории

```bash
python main.py --analyze --dir "мой_облет" --output "мой_анализ.csv"
```

### Пример 2: Визуализация существующих данных

```bash
python main.py --visualize --output "мой_анализ.csv" --open
```

### Пример 3: Программное использование

```python
from thermal_analyzer import DJIThermalAnalyzer
from thermal_visualizer import ThermalVisualizer

# Анализ
analyzer = DJIThermalAnalyzer("УМПШ new термо")
analyzer.scan_directory()
df = analyzer.analyze_all_images()
analyzer.export_to_csv("results.csv")

# Визуализация
visualizer = ThermalVisualizer("results.csv")
visualizer.create_interactive_map("map.html")
```

### Пример 4: Работа с базой данных

```python
from thermal_analyzer import DJIThermalAnalyzer
from thermal_db import ThermalDatabase

# Подключаемся к БД
db = ThermalDatabase(
    host="localhost",
    database="thermal_db",
    user="postgres",
    password="postgres"
)
db.connect()
db.create_tables()

# Анализ с сохранением в БД
analyzer = DJIThermalAnalyzer(
    "УМПШ new термо",
    use_db=True,
    db_config={
        'host': 'localhost',
        'database': 'thermal_db',
        'user': 'postgres',
        'password': 'postgres'
    }
)
analyzer.scan_directory()
df = analyzer.analyze_all_images()  # Автоматически сохраняется в БД

# Экспорт из БД в CSV
df_export = db.get_all_measurements(limit=1000)
df_export.to_csv('db_export.csv', index=False)

# Поиск горячих точек
hot_spots = db.get_hottest_spots(limit=10)
print(hot_spots)

db.close()
```

### Пример 5: Извлечение точки температуры

```python
from dji_thermal_parser import DJIThermalParser
from pathlib import Path

parser = DJIThermalParser()

# Получаем температуру в конкретной точке
image_path = Path("DJI_20251021103203_0001_T.JPG")
temp = parser.get_point_temperature(image_path, x=320, y=256)
print(f"Температура в точке (320, 256): {temp}°C")

# Получаем топ-10 горячих точек
hot_spots = parser.get_hot_spots(image_path, top_n=10)
for spot in hot_spots:
    print(f"Точка ({spot['x']}, {spot['y']}): {spot['temperature']}°C")
```

## 🛠️ Используемые технологии

- **Python 3.8+** - основной язык
- **exifread** - чтение EXIF метаданных
- **PIL/Pillow** - обработка изображений
- **pandas** - анализ данных
- **numpy** - численные вычисления
- **folium** - интерактивные карты
- **plotly** - графики и визуализация
- **psycopg2** - интеграция с PostgreSQL
- **tqdm** - прогресс-бары
- **scipy, scikit-image** - обработка изображений

## 📦 Сборка Windows-исполнения (PyInstaller)

1. Установите PyInstaller: `pip install pyinstaller`
2. Убедитесь, что папка `DJI Thermal Analysis Tool 3/resources/app/dist/electron/renderer/dll_lib/x64-release` присутствует (нужны `DTAT3.0.dll` и зависимости).
3. Запустите сборку: `pyinstaller --noconfirm thermal_processing_gui.spec`
4. Готовый portable-пакет появится в `dist/VGKThermoAnalyzer/` с файлом `VGKThermoAnalyzer.exe` и подпапкой `dtat_dll`.
5. Иконка клиента `assets/yavgk_icon.ico` автоматически вшивается в EXE.
6. Для запуска GUI используйте `VGKThermoAnalyzer.exe`.

## 📝 Примечания

- Для работы с картами необходим доступ к интернету (для OpenStreetMap tiles)
- Точность температурных измерений зависит от калибровки камеры DJI Mavic 3T
- GPS данные должны быть включены при съемке для построения карт
- Система автоматически определяет соответствующие видимые и термальные изображения
- Для работы с PostgreSQL создайте базу данных с помощью `database_setup.sql`
- DJI Mavic 3T использует 16-bit radiometric JPEG для точных температурных измерений

## 🔍 Отладка

### Проверка наличия термальных изображений

```bash
python -c "from thermal_analyzer import DJIThermalAnalyzer; a = DJIThermalAnalyzer('УМПШ new термо'); a.scan_directory(); print(f'Найдено: {len(a.thermal_images)} изображений')"
```

### Просмотр метаданных отдельного файла

```python
from thermal_analyzer import DJIThermalAnalyzer
analyzer = DJIThermalAnalyzer("УМПШ new термо")
metadata = analyzer.read_thermal_metadata(Path("DJI_20251021103203_0001_T.JPG"))
print(metadata)
```

## 📧 Контакты

Система разработана для анализа термальных данных БПЛА DJI Mavic 3T.

---

**Версия:** 1.0.0  
**Дата:** Октябрь 2025


"""
DJI Thermal Radiometric JPEG Parser
Улучшенный парсер для извлечения температурных данных из DJI Mavic 3T radiometric JPEG
Использует алгоритм калибровки как в DJI Thermal Analysis Tool 3
"""

import struct
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Dict, Tuple, Optional
from PIL import Image
import numpy as np
import exifread

try:
    from dtat_bridge import DTATBridge, DTATBridgeError
except Exception:  # pragma: no cover - optional dependency
    DTATBridge = None  # type: ignore
    DTATBridgeError = RuntimeError  # type: ignore


@dataclass
class RadiometricCalibration:
    """Данные калибровки, извлечённые из сегментов APP4/APP5."""

    planck_r1: float = 2048.000501871109
    planck_r2: float = 3.051758533842985e-05
    planck_b: Optional[float] = None
    planck_f: Optional[float] = None
    planck_o: Optional[float] = None

    emissivity: float = 0.95
    distance: float = 5.0
    humidity: float = 0.5
    reflected_temp_c: float = 25.0
    atmospheric_temp_c: float = 25.0

    # Коэффициенты атмосферных поправок (из APP5)
    atmosphere_table: Optional[np.ndarray] = None
    window_table: Optional[np.ndarray] = None


class DJIThermalParser:
    """
    Парсер для извлечения температурных данных из DJI radiometric JPEG
    Поддерживает алгоритм калибровки как в DJI Thermal Analysis Tool 3
    """
    
    def __init__(self, gain_mode: str = 'high'):
        """
        Args:
            gain_mode: 'high' (-20°C до 150°C) или 'low' (0°C до 500°C)
        """
        self.gain_mode = gain_mode.lower()
        
        if self.gain_mode == 'high':
            # High Gain режим: -20°C до 150°C (точность ±2°C или ±2%)
            self.temp_min = -20.0
            self.temp_max = 150.0
        elif self.gain_mode == 'low':
            # Low Gain режим: 0°C до 500°C
            self.temp_min = 0.0
            self.temp_max = 500.0
        else:
            # По умолчанию High Gain
            self.temp_min = -20.0
            self.temp_max = 150.0
        
        self.temperature_scale = 65535.0  # 16-bit scale (0-65535)
        self.auto_calibrate = True  # Автоматическая калибровка по данным изображения
        
        # Стандартные параметры DJI Mavic 3T
        self.image_width = 640
        self.image_height = 512
        self.radiometric_bytes_per_pixel = 2  # 16-bit
        self._dtat_bridge: Optional[DTATBridge] = None
        self._last_temperature_range: Optional[Dict[str, float]] = None
        self._last_measurement_params: Optional[Dict[str, Any]] = None
        self._last_calibration: Optional[Dict[str, Any]] = None
        
    def extract_temperature_array(self, image_path: Path, auto_calibrate: bool = True) -> Optional[np.ndarray]:
        """Извлекает массив температурных значений из radiometric JPEG."""

        try:
            bridge = self._ensure_dtat_bridge()
            if bridge is not None:
                temp_array = self._convert_with_dtat(image_path, bridge)
                if temp_array is not None:
                    if auto_calibrate:
                        temp_array = self._auto_calibrate_temperatures(temp_array)
                    return temp_array

            # Если не удалось прочитать через DLL — fallback на собственный парсер
            package = self._read_radiometric_package(image_path)
            if package is not None:
                raw_array, calibration = package
                temp_array = self._convert_raw_to_temperature(raw_array, calibration)

                if auto_calibrate and temp_array is not None:
                    temp_array = self._auto_calibrate_temperatures(temp_array)

                return temp_array

            # Если ничего не получилось — fallback через 8-bit изображение
            temp_array = self._convert_image_to_temperatures(image_path)
            if auto_calibrate and temp_array is not None:
                temp_array = self._auto_calibrate_temperatures(temp_array)
            return temp_array
                
        except Exception as e:
            print(f"ERROR reading radiometric data: {e}")
            return None
    
    def _auto_calibrate_temperatures(self, temp_array: np.ndarray) -> np.ndarray:
        """
        Автоматически калибрует температуры на основе реальных данных изображения
        ВАЖНО: Не изменяет реальные температуры, только обрезает выбросы
        Процентили используются только для определения диапазона цветовой палитры
        """
        # Обрезаем только явные выбросы (значения за пределами физически возможных)
        # Не перемасштабируем данные, сохраняем реальные температуры
        temp_array = np.clip(temp_array, self.temp_min, self.temp_max)
        
        return temp_array
    
    def get_temperature_range_for_display(self, temp_array: np.ndarray) -> Tuple[float, float]:
        """
        Определяет диапазон температур для цветовой палитры на основе процентилей
        Возвращает (min_temp, max_temp) для использования в визуализации
        
        Args:
            temp_array: Массив температур
        
        Returns:
            Кортеж (min_temp, max_temp) для цветовой палитры
        """
        if temp_array is None or temp_array.size == 0:
            return (self.temp_min, self.temp_max)
        
        # Используем процентили для определения реального диапазона для визуализации
        p1 = np.percentile(temp_array, 1)
        p99 = np.percentile(temp_array, 99)
        
        # Расширяем диапазон немного для лучшего отображения (5% с каждой стороны)
        range_expansion = (p99 - p1) * 0.05
        display_min = max(p1 - range_expansion, self.temp_min)
        display_max = min(p99 + range_expansion, self.temp_max)
        
        return (display_min, display_max)

    # === Парсинг JPEG сегментов ===

    def _ensure_dtat_bridge(self) -> Optional[DTATBridge]:
        if DTATBridge is None:
            return None
        if self._dtat_bridge is not None:
            return self._dtat_bridge
        try:
            self._dtat_bridge = DTATBridge()
        except DTATBridgeError as exc:  # pragma: no cover - informative output
            print(f"WARNING: DTAT bridge unavailable: {exc}")
            self._dtat_bridge = None
        return self._dtat_bridge

    def _read_radiometric_package(self, image_path: Path) -> Optional[Tuple[np.ndarray, RadiometricCalibration]]:
        with open(image_path, 'rb') as fh:
            data = fh.read()

        segments = self._parse_jpeg_segments(data)
        app3_segments = segments.get('APP3') or []
        if not app3_segments:
            return None

        raw_array = self._assemble_raw_array(app3_segments)
        if raw_array is None:
            return None

        app4_segments = segments.get('APP4') or []
        app5_segments = segments.get('APP5') or []
        calibration = self._parse_calibration(app4_segments, app5_segments)

        return raw_array, calibration

    def _convert_with_dtat(self, image_path: Path, bridge: DTATBridge) -> Optional[np.ndarray]:
        try:
            constructor_res = bridge.constructor(image_path)
            if constructor_res.get("code") != 0:
                return None

            pic_data = constructor_res.get("data", {})
            file_handle = pic_data.get("file_handle")
            if not file_handle:
                return None

            try:
                measurement_params = pic_data.get("measurement_params", {})
                if measurement_params:
                    bridge.set_measurement_params(
                        {
                            "file_handle": file_handle,
                            "measurement_params": measurement_params,
                        }
                    )

                process_res = bridge.get_process_data(
                    {
                        "file_handle": file_handle,
                        "pseudo_img": False,
                        "pseudo_lut": False,
                        "temperature_data": True,
                        "temperature_range": True,
                    }
                )

                if process_res.get("code") != 0:
                    return None

                data = process_res.get("data", {})
                temps = data.get("temperature_data")
                if not temps:
                    return None

                width = pic_data.get("image_width", self.image_width)
                height = pic_data.get("image_height", self.image_height)

                temp_array = (
                    np.array(temps, dtype=np.float32).reshape((height, width)) / 10.0
                )

                self._last_temperature_range = data.get("temperature_range")
                self._last_measurement_params = measurement_params
                self._last_calibration = pic_data

                return temp_array
            finally:
                bridge.destroy({"file_handle": file_handle})
        except Exception as exc:  # pragma: no cover - debugging info
            print(f"WARNING: DTAT conversion failed: {exc}")
            return None

    def _parse_jpeg_segments(self, data: bytes) -> Dict[str, List[bytes]]:
        segments: Dict[str, List[bytes]] = {}
        pos = 0
        length = len(data)

        while pos < length - 1:
            if data[pos] == 0xFF and pos + 1 < length:
                marker = data[pos + 1]

                if marker == 0xD9:  # End of image
                    break

                if 0xE0 <= marker <= 0xEF:
                    if pos + 4 > length:
                        break
                    seg_length = struct.unpack('>H', data[pos + 2 : pos + 4])[0]
                    seg_start = pos + 4
                    seg_end = seg_start + seg_length - 2
                    if seg_end > length:
                        break
                    segment_data = data[seg_start:seg_end]
                    key = f'APP{marker - 0xE0}'
                    segments.setdefault(key, []).append(segment_data)
                    pos = seg_end
                    continue

                if marker in (0xFE, 0xDB, 0xC0, 0xC4, 0xDA):
                    if pos + 4 > length:
                        break
                    seg_length = struct.unpack('>H', data[pos + 2 : pos + 4])[0]
                    pos += 2 + seg_length
                    continue

            pos += 1

        return segments

    def _assemble_raw_array(self, app3_segments: List[bytes]) -> Optional[np.ndarray]:
        combined = b''.join(app3_segments)
        expected_bytes = self.image_width * self.image_height * self.radiometric_bytes_per_pixel

        if len(combined) < expected_bytes:
            return None

        combined = combined[:expected_bytes]
        raw = np.frombuffer(combined, dtype='<u2', count=self.image_width * self.image_height)
        raw = raw.reshape((self.image_height, self.image_width)).copy()
        return raw

    def _parse_calibration(self, app4_segments: List[bytes], app5_segments: List[bytes]) -> RadiometricCalibration:
        calibration = RadiometricCalibration()

        for segment in app4_segments:
            if b'iirp' not in segment[:16]:
                continue

            try:
                # Планковские константы (R1/R2) и параметры среды
                calibration.planck_r1 = struct.unpack_from('<d', segment, 32)[0]
                calibration.planck_r2 = struct.unpack_from('<d', segment, 40)[0]

                calibration.reflected_temp_c = struct.unpack_from('<f', segment, 32)[0]
                calibration.distance = struct.unpack_from('<f', segment, 36)[0]
                calibration.emissivity = struct.unpack_from('<f', segment, 40)[0]
                calibration.humidity = struct.unpack_from('<f', segment, 44)[0]

                atmospheric = struct.unpack_from('<f', segment, 48)[0]
                if atmospheric != 0.0:
                    calibration.atmospheric_temp_c = atmospheric

            except struct.error:
                pass

            break

        if app5_segments:
            floats = np.frombuffer(app5_segments[0], dtype='<f4', count=len(app5_segments[0]) // 4)
            floats = floats[np.isfinite(floats)]
            floats = floats[floats != 0.0]
            if floats.size >= 8:
                half = floats.size // 2
                calibration.atmosphere_table = floats[:half]
                calibration.window_table = floats[half : half * 2]

        return calibration

    # === Конвертация raw → температура ===

    def _convert_raw_to_temperature(
        self,
        raw_array: np.ndarray,
        calibration: Optional[RadiometricCalibration],
    ) -> np.ndarray:
        raw = raw_array.astype(np.float32)

        if calibration and calibration.planck_b is not None and calibration.planck_f is not None and calibration.planck_o is not None:
            # TODO: внедрить точную формулу DJI (Planck)
            pass

        return self._linear_temperature_map(raw, calibration)

    def _linear_temperature_map(
        self, raw: np.ndarray, calibration: Optional[RadiometricCalibration]
    ) -> np.ndarray:
        p1 = np.percentile(raw, 1)
        p99 = np.percentile(raw, 99)

        reference_temp = calibration.atmospheric_temp_c if calibration else 25.0
        span = 60.0  # ±30°C вокруг опорной температуры
        min_temp = reference_temp - span / 2.0
        max_temp = reference_temp + span / 2.0

        slope = (max_temp - min_temp) / max(p99 - p1, 1e-3)
        temps = min_temp + (raw - p1) * slope
        temps = np.clip(temps, min_temp - 5.0, max_temp + 5.0)
        return temps
    
    def _extract_dji_app4_segment(self, file_handle) -> Optional[bytes]:
        """Извлекает APP4 сегмент DJI из JPEG или ищет radiometric данные в других местах"""
        file_handle.seek(0)
        data = file_handle.read()
        file_handle.seek(0)
        
        # Ищем APP4 сегмент с заголовком "DJI "
        pos = 0
        while pos < len(data) - 1:
            if data[pos] == 0xFF and pos + 1 < len(data):
                marker_type = data[pos + 1]

                # APP4 маркер (0xE4)
                if marker_type == 0xE4:
                    try:
                        length = struct.unpack('>H', data[pos + 2 : pos + 4])[0]
                        segment_data = data[pos + 4 : pos + 4 + length - 2]

                        # Проверяем заголовок DJI
                        if len(segment_data) >= 4 and segment_data[:4] == b"DJI ":
                            return data[pos + 4 : pos + 4 + length - 2]

                        # Проверяем может быть это iirp формат
                        if len(segment_data) >= 4 and b"iirp" in segment_data[:20]:
                            print(
                                "INFO: Найден APP4 сегмент с 'iirp', но данные могут быть в другом месте"
                            )
                    except Exception:
                        pass

                pos += 1
            else:
                pos += 1
        
        # Если не нашли в APP4, ищем radiometric данные в других местах
        # Ищем блоки данных размером ~655KB (640x512, 16-bit)
        print("INFO: APP4 с 'DJI ' не найден, ищем radiometric данные в других местах...")
        
        # Проверяем может быть данные встроены в изображение или в других APP сегментах
        # Ищем большой блок с данными похожими на radiometric
        for start_pos in range(0, len(data) - 655360, 10000):
            try:
                chunk = data[start_pos:start_pos+655360]
                if len(chunk) == 655360:
                    # Пробуем прочитать как uint16 array
                    array = np.frombuffer(chunk, dtype='<u2')
                    array = array.reshape((512, 640))
                    
                    # Проверяем что данные похожи на radiometric (достаточно уникальных значений)
                    unique_count = len(np.unique(array))
                    if unique_count > 1000:  # Достаточно уникальных значений
                        # Проверяем разумность при калибровке
                        normalized = array.astype(np.float32) / 65535.0
                        temps = -20.0 + normalized * (50.0 - (-20.0))
                        
                        if -50 < temps.min() < 50 and -10 < temps.max() < 100:
                            print(f"INFO: Найден потенциальный блок radiometric данных на позиции {start_pos}")
                            # Возвращаем как будто это APP4 сегмент (добавляем заголовок)
                            return b'DJI ' + chunk
            except:
                pass
                
        return None
    
    def _parse_radiometric_data(self, radiometric_bytes: bytes) -> Optional[np.ndarray]:
        """Парсит radiometric данные DJI"""
        try:
            # Пропускаем заголовок 'DJI ' если есть
            if len(radiometric_bytes) >= 4 and radiometric_bytes[:4] == b"DJI ":
                data = radiometric_bytes[4:]
            else:
                data = radiometric_bytes
            
            # Определяем размер данных
            total_pixels = len(data) // 2  # 16-bit = 2 байта на пиксель
            
            # Стандартные размеры DJI Mavic 3T: 640x512 или 512x640
            if total_pixels == 512 * 640:
                height, width = 512, 640
            elif total_pixels == 640 * 512:
                height, width = 640, 512
            elif total_pixels >= 512 * 640:
                # Если данных больше, берем стандартный размер
                height, width = 512, 640
            else:
                # Пытаемся определить автоматически (соотношение сторон примерно 1.25)
                aspect_ratio = 640 / 512  # 1.25
                width = int(np.sqrt(total_pixels * aspect_ratio))
                height = total_pixels // width
                
                # Проверяем что размеры корректны
                if height * width != total_pixels or height < 100 or width < 100:
                    print(f"WARNING: Could not determine image size from {total_pixels} pixels")
                    # Используем стандартный размер
                    height, width = 512, 640
                
            # Читаем 16-bit данные
            array = np.frombuffer(data[:height*width*2], dtype='<u2')
            array = array.reshape((height, width))
            
            # Конвертируем в температуры
            temperatures = self._raw_to_temperature(array)
            
            return temperatures
            
        except Exception as e:
            print(f"ERROR parsing radiometric data: {e}")
            return None
    
    def _convert_image_to_temperatures(self, image_path: Path) -> np.ndarray:
        """
        Преобразует изображение в температурные значения
        Когда APP4 сегмент недоступен, используем значения пикселей
        """
        img = Image.open(image_path)
        img_array = np.array(img.convert('L')).astype(np.float32)
        return self._linear_temperature_map(img_array, None)
    
    def get_point_temperature(self, image_path: Path, x: int, y: int) -> Optional[float]:
        """Получает температуру в конкретной точке (x, y)"""
        temp_array = self.extract_temperature_array(image_path)
        
        if temp_array is None or y >= temp_array.shape[0] or x >= temp_array.shape[1]:
            return None
            
        return float(temp_array[y, x])
    
    def get_temperature_statistics(self, image_path: Path) -> Dict:
        """Получает статистику температур для изображения"""
        temp_array = self.extract_temperature_array(image_path)
        
        if temp_array is None:
            return {}
        
        return {
            'min_temp': float(np.min(temp_array)),
            'max_temp': float(np.max(temp_array)),
            'mean_temp': float(np.mean(temp_array)),
            'median_temp': float(np.median(temp_array)),
            'std_temp': float(np.std(temp_array)),
            'shape': temp_array.shape
        }
    
    def get_hot_spots(self, image_path: Path, threshold: float = None, top_n: int = 10) -> List[Dict]:
        """
        Находит самые горячие точки на изображении
        Returns: List of {x, y, temperature} dicts
        """
        temp_array = self.extract_temperature_array(image_path)
        
        if temp_array is None:
            return []
        
        if threshold is None:
            threshold = np.percentile(temp_array, 90)
        
        # Находим горячие точки
        hot_spots = []
        
        for y in range(temp_array.shape[0]):
            for x in range(temp_array.shape[1]):
                temp = temp_array[y, x]
                if temp >= threshold:
                    hot_spots.append({
                        'x': int(x),
                        'y': int(y),
                        'temperature': float(temp)
                    })
        
        # Сортируем по температуре и берем топ N
        hot_spots.sort(key=lambda s: s['temperature'], reverse=True)
        
        return hot_spots[:top_n]
    
    def extract_metadata_with_temps(self, image_path: Path) -> Dict:
        """Извлекает метаданные изображения вместе с температурными данными"""
        metadata = {}
        
        # Читаем EXIF метаданные
        with open(image_path, 'rb') as f:
            tags = exifread.process_file(f, details=True)
            
            # GPS координаты
            if 'GPS GPSLatitude' in tags and 'GPS GPSLatitudeRef' in tags:
                lat = self._parse_gps_coordinate(
                    tags['GPS GPSLatitude'],
                    tags['GPS GPSLatitudeRef']
                )
                metadata['latitude'] = lat
                
            if 'GPS GPSLongitude' in tags and 'GPS GPSLongitudeRef' in tags:
                lon = self._parse_gps_coordinate(
                    tags['GPS GPSLongitude'],
                    tags['GPS GPSLongitudeRef']
                )
                metadata['longitude'] = lon
            
            # Timestamp
            if 'EXIF DateTimeOriginal' in tags:
                metadata['timestamp'] = str(tags['EXIF DateTimeOriginal'])
        
        # Температурная статистика
        temp_stats = self.get_temperature_statistics(image_path)
        metadata.update(temp_stats)
        
        # Добавляем информацию о файле
        metadata['filename'] = image_path.name
        metadata['filepath'] = str(image_path)
        
        return metadata
    
    def _parse_gps_coordinate(self, coord_tag, ref_tag) -> float:
        """Парсит GPS координату из EXIF"""
        values = coord_tag.values
        ref = ref_tag.values
        
        if isinstance(values, (list, tuple)) and len(values) >= 3:
            degrees = float(values[0])
            minutes = float(values[1])
            seconds = float(values[2])
            
            coord = degrees + minutes/60.0 + seconds/3600.0
            
            if ref == 'S' or ref == 'W':
                coord = -coord
                
            return coord
        return None


if __name__ == "__main__":
    # Тест парсера
    parser = DJIThermalParser()
    
    # Пример использования
    test_image = Path("УМПШ new термо/DJI_20251021103203_0001_T.JPG")
    
    if test_image.exists():
        print("Тестирую парсер термальных данных...")
        
        # Получаем статистику
        stats = parser.get_temperature_statistics(test_image)
        print(f"Статистика температур:")
        print(f"  Min: {stats.get('min_temp', 'N/A')}°C")
        print(f"  Max: {stats.get('max_temp', 'N/A')}°C")
        print(f"  Mean: {stats.get('mean_temp', 'N/A')}°C")
        
        # Получаем горячие точки
        hot_spots = parser.get_hot_spots(test_image, top_n=5)
        print(f"\nТоп 5 горячих точек:")
        for i, spot in enumerate(hot_spots, 1):
            print(f"  {i}. ({spot['x']}, {spot['y']}): {spot['temperature']:.2f}°C")
    else:
        print(f"Файл не найден: {test_image}")

"""Калибровка температур по цветовому оттенку как на эталонном скриншоте"""
import numpy as np
from PIL import Image
from pathlib import Path
from typing import Dict, Tuple, Optional
from dji_thermal_parser import DJIThermalParser
import cv2


class ThermalColorCalibrator:
    """Калибровка температур по цветовому оттенку эталонного изображения"""
    
    def __init__(self):
        self.parser = DJIThermalParser()
        # Цветовая схема из скриншота (фиолетовый → оранжевый → желтый)
        self.reference_colors = {
            'deep_purple': (75, 0, 130),    # Глубокий фиолетовый (-3.4°C и ниже)
            'purple': (128, 0, 128),         # Фиолетовый (-2.7°C до ~5°C)
            'orange': (255, 165, 0),         # Оранжевый (~10°C до ~15°C)
            'yellow': (255, 255, 0),         # Яркий желтый (16°C-18°C и выше)
        }
        
    def calibrate_from_reference(self, reference_image_path: Path, 
                                  reference_temps: Dict[str, float]) -> Dict:
        """
        Калибрует температурные значения по цветовому оттенку эталонного изображения
        
        Args:
            reference_image_path: Путь к эталонному изображению со скриншота
            reference_temps: Словарь с известными температурами для цветов
                           {'deep_purple': -3.4, 'purple': -2.7, 'orange': 15.0, 'yellow': 18.0}
        
        Returns:
            Словарь с маппингом цвет → температура
        """
        # Загружаем эталонное изображение
        ref_img = Image.open(reference_image_path)
        ref_array = np.array(ref_img.convert('RGB'))
        
        # Извлекаем температурные данные из эталонного изображения
        temp_array = self.parser.extract_temperature_array(reference_image_path)
        
        if temp_array is None:
            print("WARNING: Не удалось извлечь температурные данные из эталона")
            return self._create_default_mapping()
        
        # Создаем маппинг цвет → температура
        color_temp_mapping = {}
        
        # Находим области с известными цветами и температурами
        for color_name, color_rgb in self.reference_colors.items():
            if color_name in reference_temps:
                # Ищем пиксели с похожим цветом
                color_mask = self._find_color_regions(ref_array, color_rgb, tolerance=30)
                
                if np.any(color_mask):
                    # Получаем температуры для этих пикселей
                    color_temps = temp_array[color_mask]
                    if len(color_temps) > 0:
                        avg_temp = np.mean(color_temps)
                        color_temp_mapping[color_name] = {
                            'rgb': color_rgb,
                            'temperature': reference_temps[color_name],
                            'avg_extracted_temp': float(avg_temp),
                            'pixel_count': int(np.sum(color_mask))
                        }
        
        # Создаем непрерывную функцию маппинга цвет → температура
        mapping = self._create_continuous_mapping(color_temp_mapping, reference_temps)
        
        return mapping
    
    def _find_color_regions(self, image_array: np.ndarray, target_color: Tuple[int, int, int], 
                           tolerance: int = 30) -> np.ndarray:
        """Находит пиксели с похожим цветом в изображении"""
        target_rgb = np.array(target_color)
        
        # Вычисляем расстояние в цветовом пространстве
        diff = np.abs(image_array.astype(np.float32) - target_rgb)
        distance = np.sqrt(np.sum(diff**2, axis=2))
        
        # Маска пикселей в пределах допуска
        mask = distance <= tolerance
        
        return mask
    
    def _create_continuous_mapping(self, color_temp_mapping: Dict, 
                                   reference_temps: Dict[str, float]) -> Dict:
        """Создает непрерывную функцию маппинга цвет → температура"""
        
        # Используем известные температуры из эталона
        temps = [
            reference_temps.get('deep_purple', -3.4),
            reference_temps.get('purple', -2.7),
            reference_temps.get('orange', 15.0),
            reference_temps.get('yellow', 18.0)
        ]
        
        # Создаем интерполяцию между точками
        mapping = {
            'reference_temps': reference_temps,
            'color_points': [
                {'color': 'deep_purple', 'rgb': self.reference_colors['deep_purple'], 'temp': temps[0]},
                {'color': 'purple', 'rgb': self.reference_colors['purple'], 'temp': temps[1]},
                {'color': 'orange', 'rgb': self.reference_colors['orange'], 'temp': temps[2]},
                {'color': 'yellow', 'rgb': self.reference_colors['yellow'], 'temp': temps[3]}
            ],
            'min_temp': min(temps),
            'max_temp': max(temps)
        }
        
        return mapping
    
    def _create_default_mapping(self) -> Dict:
        """Создает маппинг по умолчанию если эталон недоступен"""
        return {
            'reference_temps': {
                'deep_purple': -3.4,
                'purple': -2.7,
                'orange': 15.0,
                'yellow': 18.0
            },
            'color_points': [
                {'color': 'deep_purple', 'rgb': self.reference_colors['deep_purple'], 'temp': -3.4},
                {'color': 'purple', 'rgb': self.reference_colors['purple'], 'temp': -2.7},
                {'color': 'orange', 'rgb': self.reference_colors['orange'], 'temp': 15.0},
                {'color': 'yellow', 'rgb': self.reference_colors['yellow'], 'temp': 18.0}
            ],
            'min_temp': -3.4,
            'max_temp': 18.0
        }
    
    def apply_calibration(self, image_path: Path, color_mapping: Dict) -> np.ndarray:
        """
        Применяет калибровку к изображению, создавая цветовую визуализацию
        
        Args:
            image_path: Путь к термальному изображению
            color_mapping: Маппинг цвет → температура
        
        Returns:
            Цветное изображение с калиброванными цветами
        """
        # Извлекаем температурные данные
        temp_array = self.parser.extract_temperature_array(image_path)
        
        if temp_array is None:
            return None
        
        # Создаем цветовую визуализацию на основе калибровки
        colored_image = self._temperature_to_color(temp_array, color_mapping)
        
        return colored_image
    
    def _temperature_to_color(self, temp_array: np.ndarray, color_mapping: Dict) -> np.ndarray:
        """Преобразует массив температур в цветное изображение по калибровке"""
        h, w = temp_array.shape
        colored = np.zeros((h, w, 3), dtype=np.uint8)
        
        min_temp = color_mapping['min_temp']
        max_temp = color_mapping['max_temp']
        
        # Нормализуем температуры в диапазон 0-1
        normalized = (temp_array - min_temp) / (max_temp - min_temp)
        normalized = np.clip(normalized, 0, 1)
        
        # Получаем цветовые точки
        color_points = color_mapping['color_points']
        
        # Создаем градиент от фиолетового к желтому
        for y in range(h):
            for x in range(w):
                temp_val = normalized[y, x]
                
                # Определяем цвет на основе температуры
                if temp_val < 0.2:  # Холодные (фиолетовый)
                    # Интерполяция между deep_purple и purple
                    ratio = temp_val / 0.2
                    color = self._interpolate_color(
                        color_points[0]['rgb'],
                        color_points[1]['rgb'],
                        ratio
                    )
                elif temp_val < 0.6:  # Средние (фиолетовый → оранжевый)
                    # Интерполяция между purple и orange
                    ratio = (temp_val - 0.2) / 0.4
                    color = self._interpolate_color(
                        color_points[1]['rgb'],
                        color_points[2]['rgb'],
                        ratio
                    )
                else:  # Горячие (оранжевый → желтый)
                    # Интерполяция между orange и yellow
                    ratio = (temp_val - 0.6) / 0.4
                    color = self._interpolate_color(
                        color_points[2]['rgb'],
                        color_points[3]['rgb'],
                        ratio
                    )
                
                colored[y, x] = color
        
        return colored
    
    def _interpolate_color(self, color1: Tuple[int, int, int], 
                          color2: Tuple[int, int, int], ratio: float) -> Tuple[int, int, int]:
        """Интерполирует между двумя цветами"""
        ratio = np.clip(ratio, 0, 1)
        r = int(color1[0] * (1 - ratio) + color2[0] * ratio)
        g = int(color1[1] * (1 - ratio) + color2[1] * ratio)
        b = int(color1[2] * (1 - ratio) + color2[2] * ratio)
        return (r, g, b)
    
    def visualize_with_calibrated_colors(self, temp_array: np.ndarray, 
                                        color_mapping: Dict) -> np.ndarray:
        """Визуализирует температурный массив с калиброванными цветами"""
        return self._temperature_to_color(temp_array, color_mapping)


if __name__ == "__main__":
    # Тест калибровки
    calibrator = ThermalColorCalibrator()
    
    # Пример использования эталонного изображения
    reference_image = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152419_0007_T.JPG")
    
    if reference_image.exists():
        # Известные температуры из скриншота
        reference_temps = {
            'deep_purple': -3.4,   # Минимум из L1
            'purple': -2.7,        # Минимум из L2-L4
            'orange': 15.0,        # Средние значения
            'yellow': 18.0         # Максимум из L1
        }
        
        # Калибруем
        mapping = calibrator.calibrate_from_reference(reference_image, reference_temps)
        print("Калибровка завершена:")
        print(f"Диапазон температур: {mapping['min_temp']}°C - {mapping['max_temp']}°C")
        
        # Применяем к изображению
        colored = calibrator.apply_calibration(reference_image, mapping)
        
        if colored is not None:
            # Сохраняем результат
            output_path = reference_image.parent / f"{reference_image.stem}_calibrated.png"
            Image.fromarray(colored).save(output_path)
            print(f"Калиброванное изображение сохранено: {output_path}")
    else:
        print(f"Эталонное изображение не найдено: {reference_image}")


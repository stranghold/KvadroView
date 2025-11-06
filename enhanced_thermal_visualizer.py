"""
Улучшенная система калибровки и визуализации DJI Thermal
Основано на параметрах из DJI Thermal Analysis Tool 3
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from typing import Dict, Tuple, Optional
from dji_thermal_parser import DJIThermalParser
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors


class EnhancedThermalVisualizer:
    """
    Улучшенная визуализация термальных изображений как в DTAT 3
    Поддерживает:
    - Параметры калибровки (emissivity, reflected temp, humidity, distance)
    - Цветовые палитры (lava/ironbow)
    - Настройка температурного диапазона (-10°C до +30°C)
    """
    
    def __init__(self, 
                 emissivity: float = 0.95,
                 reflected_temp: float = 25.0,
                 humidity: float = 50.0,
                 distance: float = 5.0):
        """
        Args:
            emissivity: Коэффициент излучательной способности (0.95 по умолчанию)
            reflected_temp: Отраженная температура (°C, 25.0 по умолчанию)
            humidity: Влажность (%)
            distance: Расстояние до объекта (м)
        """
        self.emissivity = emissivity
        self.reflected_temp = reflected_temp
        self.humidity = humidity
        self.distance = distance
        
        self.parser = DJIThermalParser(gain_mode='high')
        
        # Цветовые палитры как в DTAT 3
        self.palettes = {
            'lava': self._create_lava_palette(),
            'ironbow': self._create_ironbow_palette(),
            'rainbow': self._create_rainbow_palette()
        }
    
    def _create_lava_palette(self) -> Dict:
        """Создает палитру 'lava' как в DTAT 3"""
        # Температурный диапазон из скриншота: -6.8°C до 24°C
        # Пользователь хочет: -10°C до +30°C
        temp_min = -10.0
        temp_max = 30.0
        
        # Цвета: темно-фиолетовый → фиолетовый → синий → зеленый → желтый → оранжевый → красный → белый
        colors = [
            (0.0, (75, 0, 130)),      # Deep purple (-10°C)
            (0.15, (128, 0, 128)),    # Purple (-5°C)
            (0.25, (0, 0, 255)),      # Blue (0°C)
            (0.4, (0, 255, 0)),       # Green (8°C)
            (0.55, (255, 255, 0)),    # Yellow (15°C)
            (0.7, (255, 165, 0)),     # Orange (21°C)
            (0.85, (255, 0, 0)),      # Red (26°C)
            (1.0, (255, 255, 255))    # White (30°C)
        ]
        
        return {
            'temp_min': temp_min,
            'temp_max': temp_max,
            'colors': colors
        }
    
    def _create_ironbow_palette(self) -> Dict:
        """Создает палитру 'ironbow' (IronRed)"""
        temp_min = -10.0
        temp_max = 30.0
        
        # Цвета: черный → темно-синий → синий → голубой → зеленый → желтый → оранжевый → красный → белый
        colors = [
            (0.0, (0, 0, 0)),         # Black (-10°C)
            (0.1, (0, 0, 100)),       # Dark blue (-7°C)
            (0.2, (0, 0, 255)),       # Blue (-4°C)
            (0.3, (0, 128, 255)),     # Light blue (0°C)
            (0.45, (0, 255, 255)),    # Cyan (8°C)
            (0.6, (0, 255, 0)),       # Green (16°C)
            (0.75, (255, 255, 0)),    # Yellow (23°C)
            (0.9, (255, 0, 0)),       # Red (28°C)
            (1.0, (255, 255, 255))    # White (30°C)
        ]
        
        return {
            'temp_min': temp_min,
            'temp_max': temp_max,
            'colors': colors
        }
    
    def _create_rainbow_palette(self) -> Dict:
        """Создает радужную палитру"""
        temp_min = -10.0
        temp_max = 30.0
        
        colors = [
            (0.0, (128, 0, 128)),     # Purple (-10°C)
            (0.2, (0, 0, 255)),       # Blue (-4°C)
            (0.4, (0, 255, 255)),     # Cyan (6°C)
            (0.6, (0, 255, 0)),       # Green (16°C)
            (0.8, (255, 255, 0)),     # Yellow (26°C)
            (1.0, (255, 0, 0))        # Red (30°C)
        ]
        
        return {
            'temp_min': temp_min,
            'temp_max': temp_max,
            'colors': colors
        }
    
    def temperature_to_color(self, temp_array: np.ndarray, palette_name: str = 'lava') -> np.ndarray:
        """
        Конвертирует массив температур в цветовое изображение
        
        Args:
            temp_array: Массив температур
            palette_name: Имя палитры ('lava', 'ironbow', 'rainbow')
        
        Returns:
            RGB изображение (H, W, 3)
        """
        palette = self.palettes.get(palette_name, self.palettes['lava'])
        
        temp_min = palette['temp_min']
        temp_max = palette['temp_max']
        
        # Нормализуем температуры в диапазон [0, 1]
        normalized = np.clip((temp_array - temp_min) / (temp_max - temp_min), 0.0, 1.0)
        
        # Создаем цветовое изображение
        height, width = temp_array.shape
        rgb_image = np.zeros((height, width, 3), dtype=np.uint8)
        
        colors = palette['colors']
        
        # Интерполируем цвета
        for y in range(height):
            for x in range(width):
                norm_val = normalized[y, x]
                
                # Находим два цвета для интерполяции
                for i in range(len(colors) - 1):
                    if colors[i][0] <= norm_val <= colors[i+1][0]:
                        # Линейная интерполяция между цветами
                        t = (norm_val - colors[i][0]) / (colors[i+1][0] - colors[i][0] + 1e-10)
                        color1 = np.array(colors[i][1])
                        color2 = np.array(colors[i+1][1])
                        rgb_image[y, x] = color1 + t * (color2 - color1)
                        break
        
        return rgb_image
    
    def visualize_thermal_image(self, image_path: Path, 
                                palette_name: str = 'lava',
                                output_path: Optional[Path] = None,
                                add_scale: bool = True) -> Image.Image:
        """
        Визуализирует термальное изображение как в DTAT 3
        
        Args:
            image_path: Путь к термальному изображению
            palette_name: Имя палитры
            output_path: Путь для сохранения (опционально)
            add_scale: Добавить цветовую шкалу
        
        Returns:
            PIL Image
        """
        # Извлекаем температурные данные
        temp_array = self.parser.extract_temperature_array(image_path, auto_calibrate=True)
        
        if temp_array is None:
            print(f"ERROR: Не удалось извлечь температурные данные из {image_path}")
            return None
        
        # Конвертируем в цвета
        rgb_array = self.temperature_to_color(temp_array, palette_name)
        
        # Создаем изображение
        thermal_img = Image.fromarray(rgb_array)
        
        # Добавляем цветовую шкалу если нужно
        if add_scale:
            thermal_img = self._add_color_scale(thermal_img, palette_name)
        
        # Сохраняем если указан путь
        if output_path:
            thermal_img.save(output_path, quality=95)
            print(f"Saved: {output_path}")
        
        return thermal_img
    
    def _add_color_scale(self, image: Image.Image, palette_name: str) -> Image.Image:
        """Добавляет цветовую шкалу справа от изображения"""
        palette = self.palettes.get(palette_name, self.palettes['lava'])
        
        # Создаем шкалу
        scale_width = 50
        scale_height = image.height
        
        scale_img = Image.new('RGB', (scale_width, scale_height), (255, 255, 255))
        draw = ImageDraw.Draw(scale_img)
        
        temp_min = palette['temp_min']
        temp_max = palette['temp_max']
        
        # Рисуем градиент
        for y in range(scale_height):
            norm_val = 1.0 - (y / scale_height)  # Инвертируем (горячее сверху)
            temp = temp_min + norm_val * (temp_max - temp_min)
            
            # Находим цвет для этой температуры
            normalized = (temp - temp_min) / (temp_max - temp_min)
            colors = palette['colors']
            
            for i in range(len(colors) - 1):
                if colors[i][0] <= normalized <= colors[i+1][0]:
                    t = (normalized - colors[i][0]) / (colors[i+1][0] - colors[i][0] + 1e-10)
                    color1 = colors[i][1]
                    color2 = colors[i+1][1]
                    color = tuple(int(c1 + t * (c2 - c1)) for c1, c2 in zip(color1, color2))
                    break
            else:
                color = colors[-1][1] if normalized >= colors[-1][0] else colors[0][1]
            
            draw.rectangle([(0, y), (scale_width, y+1)], fill=color)
        
        # Добавляем подписи температур
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 10)
        except:
            font = ImageFont.load_default()
        
        # Подписи для min, max и середины
        labels = [
            (temp_max, 0),
            ((temp_min + temp_max) / 2, scale_height // 2),
            (temp_min, scale_height - 15)
        ]
        
        for temp, y_pos in labels:
            text = f"{temp:.1f}°C"
            draw.text((5, y_pos), text, fill=(255, 255, 255), font=font)
        
        # Объединяем изображение и шкалу
        result = Image.new('RGB', (image.width + scale_width, image.height), (255, 255, 255))
        result.paste(image, (0, 0))
        result.paste(scale_img, (image.width, 0))
        
        return result
    
    def get_calibration_info(self) -> Dict:
        """Возвращает информацию о параметрах калибровки"""
        return {
            'emissivity': self.emissivity,
            'reflected_temp': self.reflected_temp,
            'humidity': self.humidity,
            'distance': self.distance,
            'gain_mode': self.parser.gain_mode,
            'temp_range': f"{self.parser.temp_min}°C до {self.parser.temp_max}°C"
        }


if __name__ == "__main__":
    # Тестирование
    test_file = Path("DCIM/DJI_202511031507_003_LiveMissionRec/DJI_20251103152414_0005_T.JPG")
    
    if test_file.exists():
        print("=" * 80)
        print("ТЕСТИРОВАНИЕ УЛУЧШЕННОЙ ВИЗУАЛИЗАЦИИ")
        print("=" * 80)
        
        # Создаем визуализатор с параметрами из DTAT 3
        visualizer = EnhancedThermalVisualizer(
            emissivity=0.95,
            reflected_temp=25.0,
            humidity=50.0,
            distance=5.0
        )
        
        print("\nПараметры калибровки:")
        info = visualizer.get_calibration_info()
        for key, value in info.items():
            print(f"  {key}: {value}")
        
        # Визуализируем с палитрой 'lava'
        print("\nСоздание визуализации с палитрой 'lava' (-10°C до +30°C)...")
        output_path = Path("test_thermal_lava.jpg")
        thermal_img = visualizer.visualize_thermal_image(
            test_file,
            palette_name='lava',
            output_path=output_path,
            add_scale=True
        )
        
        if thermal_img:
            print(f"✓ Визуализация создана: {output_path}")
        else:
            print("✗ Ошибка создания визуализации")
    else:
        print(f"Тестовый файл не найден: {test_file}")


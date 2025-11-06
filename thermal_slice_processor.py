"""Анализ термального снимка: поиск минимума и максимума."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from dji_thermal_parser import DJIThermalParser
from thermal_layer_extractor import ThermalLayerExtractor


class ThermalSliceProcessor:
    """Минимально необходимая обработка одного термо-снимка."""

    def __init__(self, gain_mode: str = "high") -> None:
        self.gain_mode = gain_mode.lower()
        self.parser = DJIThermalParser(gain_mode=self.gain_mode)
        self.layer_extractor = ThermalLayerExtractor()

    def set_gain_mode(self, gain_mode: str) -> None:
        normalized = gain_mode.lower()
        if normalized not in {"high", "low"}:
            raise ValueError(f"Unsupported gain mode: {gain_mode}")
        if normalized == self.gain_mode:
            return
        self.gain_mode = normalized
        self.parser = DJIThermalParser(gain_mode=self.gain_mode)

    # ------------------------------------------------------------------
    # Основной анализ

    def analyze_image(self, image_path: Path) -> Dict[str, Optional[float]]:
        """Возвращает ключевые температуры и координаты для снимка."""

        temp_array = self.parser.extract_temperature_array(image_path, auto_calibrate=False)
        if temp_array is None or temp_array.size == 0:
            return {}

        min_temp = float(np.min(temp_array))
        max_temp = float(np.max(temp_array))
        avg_temp = float(np.mean(temp_array))

        min_idx = np.unravel_index(int(np.argmin(temp_array)), temp_array.shape)
        max_idx = np.unravel_index(int(np.argmax(temp_array)), temp_array.shape)

        min_pixel_y, min_pixel_x = int(min_idx[0]), int(min_idx[1])
        max_pixel_y, max_pixel_x = int(max_idx[0]), int(max_idx[1])

        gps_min, gps_max = self._compute_gps_coordinates(
            image_path,
            (min_pixel_x, min_pixel_y),
            (max_pixel_x, max_pixel_y),
        )

        return {
            "min_temp": min_temp,
            "max_temp": max_temp,
            "avg_temp": avg_temp,
            "min_pixel_x": min_pixel_x,
            "min_pixel_y": min_pixel_y,
            "max_pixel_x": max_pixel_x,
            "max_pixel_y": max_pixel_y,
            "min_latitude": gps_min[0],
            "min_longitude": gps_min[1],
            "max_latitude": gps_max[0],
            "max_longitude": gps_max[1],
            "image_width": temp_array.shape[1],
            "image_height": temp_array.shape[0],
        }

    # ------------------------------------------------------------------
    # Рендер аннотаций

    def annotate_image(
        self,
        image_path: Path,
        analysis: Dict[str, Optional[float]],
        use_original_image: bool = True,
    ) -> Optional[Image.Image]:
        """Возвращает изображение с отметками min/max."""

        if not analysis:
            return None

        base_img = self._load_base_image(image_path, use_original_image)
        if base_img is None:
            return None

        draw = ImageDraw.Draw(base_img)

        font_large = self._load_font(24)
        font_small = self._load_font(16)

        # Мин/макс маркеры
        min_px = (analysis["min_pixel_x"], analysis["min_pixel_y"])
        max_px = (analysis["max_pixel_x"], analysis["max_pixel_y"])

        self._draw_marker(draw, min_px, color=(0, 120, 255))
        self._draw_marker(draw, max_px, color=(255, 90, 0))

        self._draw_label(draw, min_px, f"MIN {analysis['min_temp']:.1f}°C", font_small, anchor="lb")
        self._draw_label(draw, max_px, f"MAX {analysis['max_temp']:.1f}°C", font_small, anchor="lt")

        summary_lines = [
            f"Min: {analysis['min_temp']:.1f}°C",
            f"Max: {analysis['max_temp']:.1f}°C",
            f"Avg: {analysis['avg_temp']:.1f}°C",
        ]
        self._draw_summary(draw, tuple(summary_lines), font_large)

        return base_img

    # ------------------------------------------------------------------
    # Вспомогательные методы

    def _compute_gps_coordinates(
        self,
        image_path: Path,
        min_pixel: Tuple[int, int],
        max_pixel: Tuple[int, int],
    ) -> Tuple[Tuple[Optional[float], Optional[float]], Tuple[Optional[float], Optional[float]]]:
        try:
            metadata = self.layer_extractor._extract_gps_metadata(image_path)
            if not metadata or "latitude" not in metadata:
                return (None, None), (None, None)

            with Image.open(image_path) as img:
                width, height = img.size

            altitude = metadata.get("altitude", 100)

            min_coords = self.layer_extractor._pixel_to_gps(
                min_pixel[0],
                min_pixel[1],
                width,
                height,
                metadata,
                altitude,
            )

            max_coords = self.layer_extractor._pixel_to_gps(
                max_pixel[0],
                max_pixel[1],
                width,
                height,
                metadata,
                altitude,
            )

            return min_coords, max_coords
        except Exception as exc:  # pragma: no cover - диагностическое сообщение
            print(f"WARNING: Не удалось вычислить GPS координаты: {exc}")
            return (None, None), (None, None)

    def _load_base_image(self, image_path: Path, use_original_image: bool) -> Optional[Image.Image]:
        try:
            if use_original_image:
                with Image.open(image_path) as img:
                    return img.convert("RGB")

            temp_array = self.parser.extract_temperature_array(image_path, auto_calibrate=False)
            if temp_array is None:
                with Image.open(image_path) as img:
                    return img.convert("RGB")

            # Простая визуализация: нормируем в 0..255
            norm = (temp_array - temp_array.min()) / max(float(temp_array.max() - temp_array.min()), 1e-6)
            rgb = (np.stack([norm, norm, norm], axis=-1) * 255).astype(np.uint8)
            return Image.fromarray(rgb)
        except Exception as exc:
            print(f"WARNING: Не удалось загрузить изображение {image_path}: {exc}")
            return None

    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        for font_path in (
            "C:/Windows/Fonts/arial.ttf",
            "arial.ttf",
        ):
            try:
                return ImageFont.truetype(font_path, size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _draw_marker(self, draw: ImageDraw.ImageDraw, center: Tuple[int, int], color: Tuple[int, int, int]) -> None:
        r = 6
        x, y = center
        draw.ellipse([(x - r, y - r), (x + r, y + r)], fill=color, outline=(255, 255, 255), width=2)

    def _draw_label(
        self,
        draw: ImageDraw.ImageDraw,
        center: Tuple[int, int],
        text: str,
        font: ImageFont.ImageFont,
        anchor: str = "lt",
    ) -> None:
        x, y = center
        bbox = draw.textbbox((0, 0), text, font=font)
        width = bbox[2] - bbox[0]
        height = bbox[3] - bbox[1]

        if anchor == "lt":
            text_pos = (x + 8, y - height - 8)
        elif anchor == "lb":
            text_pos = (x + 8, y + 8)
        else:
            text_pos = (x + 8, y)

        rect = [
            text_pos[0] - 4,
            text_pos[1] - 4,
            text_pos[0] + width + 4,
            text_pos[1] + height + 4,
        ]
        draw.rectangle(rect, fill=(0, 0, 0, 200))
        draw.text(text_pos, text, font=font, fill=(255, 255, 255))

    def _draw_summary(self, draw: ImageDraw.ImageDraw, lines: Tuple[str, ...], font: ImageFont.ImageFont) -> None:
        text = "\n".join(lines)
        bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=4)
        padding = 10
        rect = [
            padding,
            padding,
            padding + (bbox[2] - bbox[0]) + padding,
            padding + (bbox[3] - bbox[1]) + padding,
        ]
        draw.rectangle(rect, fill=(0, 0, 0, 180))
        draw.multiline_text((padding + 5, padding + 5), text, font=font, fill=(255, 255, 255), spacing=4)



"""
Скрипт для извлечения термальных данных и наложения их на видимые фотографии.
Дополнительно:
- сохраняет сырые температурные слои как .npy (float32) в папке layers/
- сохраняет CSV с топ-N горячими пикселями (x, y, T) в папке hotspot/
"""

from pathlib import Path
from typing import List, Dict, Optional
from PIL import Image, ImageFont, ImageDraw
import numpy as np
import matplotlib.pyplot as plt
from tqdm import tqdm
import json
import csv

from dji_thermal_parser import DJIThermalParser


class ThermalOverlayProcessor:
    """Обработчик для наложения термальных данных на видимые изображения"""

    def __init__(self, input_dir: str = 'UMPSH_new_oblet', output_dir: str = 'thermal_overlay_output', align_mode: str = 'to_thermal', cmap: str = 'hot', alpha_blend: float = 0.5, roi_grid: Optional[tuple] = None, use_global_scale: bool = False, global_percentiles: tuple = (2.0, 98.0), robust_roi: bool = True, roi_percentiles: tuple = (5.0, 95.0)):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.parser = DJIThermalParser()
        # align_mode: 'to_visible' | 'to_thermal'
        self.align_mode = align_mode
        self.cmap = cmap
        self.alpha_blend = float(alpha_blend)
        # roi_grid: (rows, cols) — если задано, рисуем сетку и считаем min/max/avg
        self.roi_grid = roi_grid
        # Глобальная шкала цвета для всех кадров (баланс по всему полету)
        self.use_global_scale = bool(use_global_scale)
        self.global_percentiles = global_percentiles
        self.global_vmin: Optional[float] = None
        self.global_vmax: Optional[float] = None
        # Робастные метрики для ROI
        self.robust_roi = bool(robust_roi)
        self.roi_percentiles = roi_percentiles

        # Создаем выходные директории
        self.output_dir.mkdir(exist_ok=True)
        (self.output_dir / 'overlay').mkdir(exist_ok=True)
        (self.output_dir / 'thermal_only').mkdir(exist_ok=True)
        (self.output_dir / 'blended').mkdir(exist_ok=True)
        (self.output_dir / 'hotspot').mkdir(exist_ok=True)
        (self.output_dir / 'layers').mkdir(exist_ok=True)
        (self.output_dir / 'annotated').mkdir(exist_ok=True)

    def find_image_pairs(self) -> List[Dict]:
        """Находит пары термальных и видимых изображений"""
        pairs: List[Dict] = []
        thermal_files = sorted([f for f in self.input_dir.glob('*_T.JPG')])
        print(f"Найдено {len(thermal_files)} термальных изображений")

        for thermal_file in thermal_files:
            visible_name = thermal_file.name.replace('_T.JPG', '_V.JPG')
            visible_file = self.input_dir / visible_name
            if visible_file.exists():
                pairs.append({'thermal': thermal_file, 'visible': visible_file, 'name': thermal_file.stem})
            else:
                print(f"Warning: не найден видимый файл для {thermal_file.name}")

        print(f"Найдено {len(pairs)} пар изображений")
        return pairs

    def extract_temperatures(self, thermal_image_path: Path) -> Optional[np.ndarray]:
        """Извлекает температурные данные из термального изображения"""
        try:
            temp_array = self.parser.extract_temperature_array(thermal_image_path)
            if temp_array is None:
                # Fallback: конвертируем яркость в температуру (диапазон -20..50°C)
                img = Image.open(thermal_image_path)
                img_array = np.array(img.convert('L'))
                temp_array = -20.0 + (img_array.astype(np.float32) / 255.0) * 70.0
            return temp_array.astype(np.float32)
        except Exception as e:
            print(f"ERROR extracting temperatures: {e}")
            return None

    def create_temperature_overlay(self, temp_array: np.ndarray, cmap: Optional[str] = None):
        """Создает цветовую карту температур (PIL.Image) и возвращает (overlay, Tmin, Tmax)."""
        if temp_array is None:
            return None
        if self.use_global_scale and self.global_vmin is not None and self.global_vmax is not None:
            temp_min = float(self.global_vmin)
            temp_max = float(self.global_vmax)
        else:
            # робастная шкала для одного кадра
            p_low, p_high = self.global_percentiles
            temp_min = float(np.percentile(temp_array, p_low))
            temp_max = float(np.percentile(temp_array, p_high))
        normalized = (temp_array - temp_min) / (temp_max - temp_min + 1e-8)
        cmap_obj = plt.get_cmap(cmap or self.cmap)
        colored = cmap_obj(normalized)
        if colored.shape[2] == 4:
            colored = colored[:, :, :3]
        overlay_img = Image.fromarray((colored * 255).astype(np.uint8))
        return overlay_img, temp_min, temp_max

    def blend_images(self, visible_img: Image.Image, thermal_overlay: Image.Image, alpha: float = 0.5) -> Image.Image:
        """Накладывает термальную карту на видимое изображение с учетом режима совмещения"""
        if self.align_mode == 'to_thermal':
            # Подгоняем видимое фото под размер термослоя (минимум интерполяции термальных данных)
            if visible_img.size != thermal_overlay.size:
                visible_img = visible_img.resize(thermal_overlay.size, Image.LANCZOS)
        else:
            # Классический режим: растягиваем термослой до размера видимого
            if thermal_overlay.size != visible_img.size:
                thermal_overlay = thermal_overlay.resize(visible_img.size, Image.LANCZOS)
        if visible_img.mode != 'RGB':
            visible_img = visible_img.convert('RGB')
        if thermal_overlay.mode != 'RGB':
            thermal_overlay = thermal_overlay.convert('RGB')
        return Image.blend(visible_img, thermal_overlay, alpha if alpha is not None else self.alpha_blend)

    def draw_temperature_info(self, image: Image.Image, temp_array: np.ndarray, temp_min: float, temp_max: float) -> Image.Image:
        """Рисует Min/Max/Avg на изображении"""
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype('arial.ttf', 32)
        except Exception:
            try:
                font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 32)
            except Exception:
                font = ImageFont.load_default()
        info = [
            f"Min: {temp_min:.1f}°C",
            f"Max: {temp_max:.1f}°C",
            f"Avg: {float(np.mean(temp_array)):.1f}°C",
        ]
        y = 10
        for line in info:
            bbox = draw.textbbox((10, y), line, font=font)
            padding = 5
            draw.rectangle([bbox[0]-padding, bbox[1]-padding, bbox[2]+padding, bbox[3]+padding], fill=(0, 0, 0, 180))
            draw.text((10, y), line, fill=(255, 255, 255), font=font)
            y += 40
        return image

    def mark_hotspot(self, image: Image.Image, temp_array: np.ndarray) -> Image.Image:
        """Помечает самую горячую точку и подписывает температуру"""
        draw = ImageDraw.Draw(image)
        max_temp = float(np.max(temp_array))
        max_y, max_x = np.unravel_index(int(np.argmax(temp_array)), temp_array.shape)
        try:
            font = ImageFont.truetype('arial.ttf', 40)
        except Exception:
            try:
                font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 40)
            except Exception:
                font = ImageFont.load_default()
        scale_x = image.size[0] / temp_array.shape[1]
        scale_y = image.size[1] / temp_array.shape[0]
        x = int(max_x * scale_x)
        y = int(max_y * scale_y)
        r = 20
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 0, 0), outline=(255, 255, 255), width=3)
        label = f"Max: {max_temp:.1f}°C"
        bbox = draw.textbbox((x - r - 120, y - r - 40), label, font=font)
        padding = 8
        draw.rectangle([bbox[0]-padding, bbox[1]-padding, bbox[2]+padding, bbox[3]+padding], fill=(255, 0, 0, 220))
        draw.text((x - r - 120, y - r - 40), label, fill=(255, 255, 255), font=font)
        return image

    def _save_top_hot_pixels_csv(self, temp_array: np.ndarray, csv_path: Path, top_n: int = 50) -> None:
        flat = temp_array.reshape(-1)
        top_n = min(top_n, flat.size)
        top_idx = np.argpartition(flat, -top_n)[-top_n:]
        top_idx = top_idx[np.argsort(flat[top_idx])[::-1]]
        w = temp_array.shape[1]
        with open(csv_path, 'w', newline='', encoding='utf-8') as cf:
            writer = csv.writer(cf)
            writer.writerow(['rank', 'x', 'y', 'temperature_c'])
            for rank, idx in enumerate(top_idx, 1):
                y, x = divmod(int(idx), w)
                writer.writerow([rank, x, y, float(temp_array[y, x])])

    def _annotate_grid(self, base_img: Image.Image, temp_array: np.ndarray, rows: int, cols: int, name: str) -> None:
        """Делит кадр на сетку rows x cols, подписывает min/max/avg, сохраняет изображение и CSV."""
        from math import ceil
        img = base_img.copy()
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype('arial.ttf', 28)
        except Exception:
            try:
                font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 28)
            except Exception:
                font = ImageFont.load_default()

        h, w = temp_array.shape
        cell_h = h // rows
        cell_w = w // cols
        scale_x = img.size[0] / w
        scale_y = img.size[1] / h

        csv_path = self.output_dir / 'annotated' / f"{name}_grid_stats.csv"
        with open(csv_path, 'w', newline='', encoding='utf-8') as cf:
            writer = csv.writer(cf)
            writer.writerow(['cell_id', 'row', 'col', 'min_c', 'max_c', 'avg_c'])

            cell_id = 1
            for r in range(rows):
                for c in range(cols):
                    y0 = r * cell_h
                    x0 = c * cell_w
                    y1 = (r + 1) * cell_h if r < rows - 1 else h
                    x1 = (c + 1) * cell_w if c < cols - 1 else w
                    block = temp_array[y0:y1, x0:x1]
                    if block.size == 0:
                        continue
                    if self.robust_roi:
                        lo, hi = self.roi_percentiles
                        vmin = float(np.percentile(block, lo))
                        vmax = float(np.percentile(block, hi))
                        mask = (block >= vmin) & (block <= vmax)
                        vavg = float(np.mean(block[mask])) if np.any(mask) else float(np.mean(block))
                    else:
                        vmin = float(np.min(block))
                        vmax = float(np.max(block))
                        vavg = float(np.mean(block))
                    writer.writerow([cell_id, r + 1, c + 1, vmin, vmax, vavg])

                    # Рисуем прямоугольник на изображении
                    rx0 = int(x0 * scale_x)
                    ry0 = int(y0 * scale_y)
                    rx1 = int(x1 * scale_x)
                    ry1 = int(y1 * scale_y)
                    draw.rectangle([rx0, ry0, rx1, ry1], outline=(200, 255, 200), width=2)
                    label = f"SQ{cell_id} AVG: {vavg:.1f}°C"
                    bbox = draw.textbbox((rx0 + 6, ry0 + 6), label, font=font)
                    draw.rectangle([bbox[0]-4, bbox[1]-4, bbox[2]+4, bbox[3]+4], fill=(0, 0, 0, 160))
                    draw.text((rx0 + 6, ry0 + 6), label, fill=(240, 240, 255), font=font)

                    # точки min/max
                    by, bx = np.unravel_index(int(np.argmin(block)), block.shape)
                    my, mx = np.unravel_index(int(np.argmax(block)), block.shape)
                    min_px = (int((x0 + bx) * scale_x), int((y0 + by) * scale_y))
                    max_px = (int((x0 + mx) * scale_x), int((y0 + my) * scale_y))
                    rdot = 6
                    draw.ellipse([max_px[0]-rdot, max_px[1]-rdot, max_px[0]+rdot, max_px[1]+rdot], fill=(255, 80, 80))
                    draw.ellipse([min_px[0]-rdot, min_px[1]-rdot, min_px[0]+rdot, min_px[1]+rdot], fill=(80, 160, 255))
                    draw.text((max_px[0]+8, max_px[1]), f"Max: {vmax:.1f}°C", fill=(255, 255, 255), font=font)
                    draw.text((min_px[0]+8, min_px[1]), f"Min: {vmin:.1f}°C", fill=(255, 255, 255), font=font)

                    cell_id += 1

        out_img = self.output_dir / 'annotated' / f"{name}_grid.jpg"
        img.save(out_img, quality=95)

    def process_single_pair(self, pair: Dict) -> Optional[Dict]:
        try:
            visible_img = Image.open(pair['visible'])
            temp_array = self.extract_temperatures(pair['thermal'])
            if temp_array is None:
                print(f"Не удалось извлечь температуры для {pair['name']}")
                return None

            overlay_img, tmin, tmax = self.create_temperature_overlay(temp_array)
            if overlay_img is None:
                print(f"Не удалось создать overlay для {pair['name']}")
                return None

            # thermal_only
            (self.output_dir / 'thermal_only' / f"{pair['name']}_thermal.png").parent.mkdir(exist_ok=True)
            overlay_img.save(self.output_dir / 'thermal_only' / f"{pair['name']}_thermal.png")

            # blended
            blended = self.blend_images(visible_img, overlay_img, alpha=None)
            blended = self.draw_temperature_info(blended, temp_array, tmin, tmax)
            blended.save(self.output_dir / 'blended' / f"{pair['name']}_blended.jpg", quality=95)

            # overlay strong
            overlay_full = self.blend_images(visible_img, overlay_img, alpha=0.7)
            overlay_full = self.draw_temperature_info(overlay_full, temp_array, tmin, tmax)
            overlay_full.save(self.output_dir / 'overlay' / f"{pair['name']}_overlay.jpg", quality=95)

            # hotspot annotated + CSV + raw layer
            hotspot_img = self.blend_images(visible_img, overlay_img, alpha=0.6)
            hotspot_img = self.draw_temperature_info(hotspot_img, temp_array, tmin, tmax)
            hotspot_img = self.mark_hotspot(hotspot_img, temp_array)
            hotspot_img.save(self.output_dir / 'hotspot' / f"{pair['name']}_hotspot.jpg", quality=95)

            np.save(self.output_dir / 'layers' / f"{pair['name']}_temps.npy", temp_array.astype(np.float32))
            self._save_top_hot_pixels_csv(temp_array, self.output_dir / 'hotspot' / f"{pair['name']}_hotspots.csv")

            # ROI grid, если задано
            if self.roi_grid and isinstance(self.roi_grid, tuple) and len(self.roi_grid) == 2:
                rows, cols = int(self.roi_grid[0]), int(self.roi_grid[1])
                try:
                    base_for_grid = self.blend_images(visible_img, overlay_img, alpha=0.5)
                    self._annotate_grid(base_for_grid, temp_array, rows, cols, pair['name'])
                except Exception as e:
                    print(f"WARNING: grid annotate failed for {pair['name']}: {e}")

            return {
                'name': pair['name'],
                'temp_min': float(tmin),
                'temp_max': float(tmax),
                'temp_avg': float(np.mean(temp_array)),
            }
        except Exception as e:
            print(f"ERROR processing {pair['name']}: {e}")
            return None

    def process_all(self, limit: Optional[int] = None) -> List[Dict]:
        pairs = self.find_image_pairs()
        if limit:
            pairs = pairs[:limit]
        print(f"\nОбрабатываем {len(pairs)} пар изображений...")

        results: List[Dict] = []
        for pair in tqdm(pairs, desc='Обработка'):
            res = self.process_single_pair(pair)
            if res:
                results.append(res)

        stats = {'total_processed': len(results), 'images': results}
        with open(self.output_dir / 'statistics.json', 'w', encoding='utf-8') as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)

        print(f"\n[OK] Обработано {len(results)} изображений")
        print(f"[OK] Результаты сохранены в: {self.output_dir}")
        print(f"  - thermal_only/: только термальные карты")
        print(f"  - blended/: наложение с альфа=0.5")
        print(f"  - overlay/: наложение с альфа=0.7")
        print(f"  - hotspot/: с помеченной самой горячей точкой и CSV")
        print(f"  - layers/: сырые температурные слои .npy")
        print(f"  - statistics.json: статистика температур")

        if results:
            all_t = [r['temp_avg'] for r in results]
            print("\nОбщая статистика температур:")
            print(f"  Мин: {min(all_t):.1f}°C")
            print(f"  Макс: {max(all_t):.1f}°C")
            print(f"  Средняя: {np.mean(all_t):.1f}°C")
        return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Thermal Overlay Processor')
    parser.add_argument('--input', type=str, default='UMPSH_new_oblet', help='Входная директория с изображениями')
    parser.add_argument('--output', type=str, default='thermal_overlay_output', help='Выходная директория')
    parser.add_argument('--limit', type=int, default=None, help='Ограничить количество обрабатываемых изображений')
    args = parser.parse_args()

    processor = ThermalOverlayProcessor(input_dir=args.input, output_dir=args.output)
    processor.process_all(limit=args.limit)


if __name__ == '__main__':
    main()



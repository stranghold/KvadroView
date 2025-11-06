"""Главный модуль обработки термальных изображений с группировкой по GPS."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from tqdm import tqdm

from thermal_slice_processor import ThermalSliceProcessor
from gps_cluster_processor import GPSClusterProcessor


class ThermalScaleProcessor:
    """Главный процессор для обработки термальных изображений с группировкой и срезами"""
    
    def __init__(
        self,
        output_dir: Optional[Path] = None,
        gain_mode: str = "high",
    ):
        normalized_mode = gain_mode.lower()
        if normalized_mode not in {"high", "low"}:
            raise ValueError(f"Unsupported gain mode: {gain_mode}")

        self.gain_mode = normalized_mode
        self.scale_base_name = "scale1"
        self.slice_processor = ThermalSliceProcessor(self.gain_mode)
        self.cluster_processor = GPSClusterProcessor()
        self.output_dir = output_dir
    
    def process_directory(self, input_dir: Path, reference_image: Optional[Path] = None) -> Dict:
        """
        Обрабатывает все термальные изображения в директории
        
        Args:
            input_dir: Директория с термальными фото
            reference_image: Эталонное изображение для калибровки цветов (опционально)
        
        Returns:
            Словарь с результатами обработки
        """
        print(f"Старт обработки директории: {input_dir}")

        if reference_image is not None:
            print("INFO: reference_image передан, но в упрощённом режиме не используется.")
        
        # Создаем выходные папки
        if self.output_dir is None:
            self.output_dir = input_dir / 'processed'

        output_photos = self.output_dir / '1.1'
        output_reports = self.output_dir / '1.2'

        output_photos.mkdir(parents=True, exist_ok=True)
        output_reports.mkdir(parents=True, exist_ok=True)
        
        # Обновляем режим усиления перед началом обработки
        self.slice_processor.set_gain_mode(self.gain_mode)

        # 1. Извлекаем GPS координаты всех фото
        print("\n1. Извлечение GPS координат...")
        gps_data = self.cluster_processor.extract_gps_from_images(input_dir)
        print(f"   Найдено фото с GPS: {len(gps_data)}")
        
        if len(gps_data) == 0:
            print("ERROR: Не найдено фото с GPS координатами")
            return {}
        
        # 2. Анализируем протяженность склада
        print("\n2. Анализ протяженности склада...")
        analysis = self.cluster_processor.analyze_warehouse_length(gps_data)
        print(f"   Общая длина: {analysis['total_length_m']:.1f} м")
        print(f"   Среднее расстояние между фото: {analysis['avg_distance_between_photos']:.1f} м")
        
        # 3. Группируем фото по расстоянию ~3м
        print("\n3. Группировка фото по расстоянию ~3м...")
        groups = self.cluster_processor.cluster_by_distance(gps_data, max_distance_m=3.0)
        print(f"   Создано групп: {len(groups)}")
        
        # 4. Обрабатываем каждую группу
        print("\n4. Обработка групп и поиск min/max...")
        print(f"   Gain mode: {self.gain_mode.upper()}")

        all_results, ordered_photos = self._process_groups(groups, output_photos)
        
        # 5. Генерируем TXT отчеты
        print("\n5. Генерация TXT отчетов...")
        self._generate_txt_reports(all_results, ordered_photos, output_reports)
        
        # 6. Сохраняем общую статистику
        summary = self._build_summary(gps_data, groups, all_results, analysis)

        summary_path = output_reports / 'summary.json'
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        print(f"\nОбработка завершена!")
        print(f"  Аннотированные фото: {output_photos}")
        print(f"  TXT отчеты: {output_reports}")
        print(f"  Всего обработано групп: {len(groups)}")

        return summary
    
    def process_selected_groups(self, input_dir: Path, selected_scale_ids: List[str],
                               reference_image: Optional[Path] = None) -> Dict:
        """Обрабатывает только выбранные группы (scale)."""

        print(f"Processing selected scales: {', '.join(selected_scale_ids)}")

        if reference_image is not None:
            print("INFO: reference_image передан, но в упрощённом режиме не используется.")

        if self.output_dir is None:
            self.output_dir = input_dir / 'processed'

        output_photos = self.output_dir / '1.1'
        output_reports = self.output_dir / '1.2'

        output_photos.mkdir(parents=True, exist_ok=True)
        output_reports.mkdir(parents=True, exist_ok=True)

        gps_data = self.cluster_processor.extract_gps_from_images(input_dir)
        if len(gps_data) == 0:
            print("ERROR: No photos with GPS coordinates found")
            return {}

        analysis = self.cluster_processor.analyze_warehouse_length(gps_data)
        groups = self.cluster_processor.cluster_by_distance(gps_data, max_distance_m=3.0)
        selected_groups = {
            scale_id: groups[scale_id]
            for scale_id in selected_scale_ids
            if scale_id in groups
        }

        if not selected_groups:
            print("WARNING: Selected scales not found in groups")
            return {}

        self.slice_processor.set_gain_mode(self.gain_mode)
        print(f"   Gain mode: {self.gain_mode.upper()}")

        all_results, ordered_photos = self._process_groups(selected_groups, output_photos)
        self._generate_txt_reports(all_results, ordered_photos, output_reports)

        summary = self._build_summary(gps_data, selected_groups, all_results, analysis)

        summary_path = output_reports / 'summary_selected.json'
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        print(f"Selected groups processed: {', '.join(all_results.keys())}")
        return summary
    
    def set_gain_mode(self, gain_mode: str) -> None:
        normalized_mode = gain_mode.lower()
        if normalized_mode not in {"high", "low"}:
            raise ValueError(f"Unsupported gain mode: {gain_mode}")
        self.gain_mode = normalized_mode
        self.slice_processor.set_gain_mode(normalized_mode)

    def _process_groups(
        self, groups: Dict[str, Dict], output_photos: Path
    ) -> Tuple[Dict[str, Dict], List[Dict[str, Any]]]:
        """Обрабатывает группы и создаёт аннотированные изображения."""

        self.slice_processor.set_gain_mode(self.gain_mode)

        all_results: Dict[str, Dict] = {}
        ordered_photos: List[Dict[str, Any]] = []
        global_index = 1

        for scale_id, group_info in groups.items():
            print(f"\n   Обработка {scale_id}:")
            print(f"     Фото в группе: {group_info['photo_count']}")
            print(f"     Длина участка: {group_info['length_m']:.1f} м")

            photo_results = []

            for index, img_info in enumerate(
                tqdm(group_info['images'], desc=f"      {scale_id}", leave=False), start=1
            ):
                img_path = Path(img_info['filepath'])

                analysis = self.slice_processor.analyze_image(img_path)
                if not analysis:
                    continue

                annotated = self.slice_processor.annotate_image(
                    img_path,
                    analysis,
                    use_original_image=True,
                )

                if annotated is None:
                    continue

                photo_id = f"{self.scale_base_name}-{global_index}"
                annotated_filename = f"{photo_id}.jpg"
                annotated_path = output_photos / annotated_filename
                annotated.save(annotated_path, quality=95)

                analysis = {**analysis}
                analysis.update(
                    {
                        "photo_id": photo_id,
                        "scale_id": scale_id,
                        "sequence_index": index,
                        "global_index": global_index,
                        "source_image": str(img_path),
                        "annotated_image": str(annotated_path),
                        "gain_mode": self.gain_mode,
                    }
                )

                photo_results.append(analysis)
                ordered_photos.append(analysis)
                global_index += 1

            all_results[scale_id] = {
                "group_info": group_info,
                "photos": photo_results,
            }

        return all_results, ordered_photos

    def _build_summary(
        self,
        gps_data: List[Dict],
        groups: Dict[str, Dict],
        all_results: Dict[str, Dict],
        warehouse_analysis: Optional[Dict],
    ) -> Dict:
        """Формирует сводную статистику по обработке."""

        processed_photos = sum(len(result.get("photos", [])) for result in all_results.values())

        summary = {
            "total_photos_with_gps": len(gps_data),
            "total_photos": processed_photos,
            "processed_groups": len(groups),
            "total_groups": len(groups),
            "processed_photos": processed_photos,
            "warehouse_length_m": None,
            "avg_distance_between_photos_m": None,
            "gain_mode": self.gain_mode,
            "groups": {},
        }

        if warehouse_analysis:
            summary["warehouse_length_m"] = warehouse_analysis.get("total_length_m")
            summary["avg_distance_between_photos_m"] = warehouse_analysis.get(
                "avg_distance_between_photos"
            )

        for scale_id, result in all_results.items():
            photos = result.get("photos", [])
            min_temp = min((photo["min_temp"] for photo in photos), default=None)
            max_temp = max((photo["max_temp"] for photo in photos), default=None)

            summary["groups"][scale_id] = {
                "photo_count": len(photos),
                "segment_length_m": result["group_info"].get("length_m"),
                "temperature_min": min_temp,
                "temperature_max": max_temp,
                "photo_ids": [photo["photo_id"] for photo in photos],
            }

        return summary

    def _generate_txt_reports(
        self, all_results: Dict, ordered_photos: List[Dict[str, Any]], output_dir: Path
    ) -> None:
        """Генерирует единый TXT-файл с минимумом/максимумом для всех снимков."""

        def format_coords(lat: Optional[float], lon: Optional[float]) -> str:
            if lat is None or lon is None:
                return "N/A"
            return f"{lat:.6f},{lon:.6f}"

        lines: List[str] = []
        lines.append(f"Gain mode: {self.gain_mode.upper()}")
        lines.append("")

        # Удаляем старые файлы отчётов, если они остались от предыдущих запусков
        for old_report in output_dir.glob("scale*_info.txt"):
            try:
                old_report.unlink()
            except OSError:
                pass

        for photo in sorted(ordered_photos, key=lambda p: p.get("global_index", 0)):
            lines.append(photo["photo_id"])
            lines.append(
                f"  min {photo['min_temp']:.1f} {format_coords(photo.get('min_latitude'), photo.get('min_longitude'))}"
            )
            lines.append(
                f"  max {photo['max_temp']:.1f} {format_coords(photo.get('max_latitude'), photo.get('max_longitude'))}"
            )
            lines.append(f"  image {photo['annotated_image']}")
            lines.append("")

        if not ordered_photos:
            lines.append("No photos processed.")

        txt_path = output_dir / "scale_summary.txt"
        with open(txt_path, "w", encoding="utf-8") as file:
            file.write("\n".join(lines))

        print(f"  TXT report saved: {txt_path}")


if __name__ == "__main__":
    # Setup UTF-8 encoding for main script
    from encoding_utils import setup_utf8_encoding
    setup_utf8_encoding()
    
    # Тест обработки
    processor = ThermalScaleProcessor()
    
    input_dir = Path("DCIM/DJI_202511031507_003_LiveMissionRec")
    reference_image = input_dir / "DJI_20251103152419_0007_T.JPG"
    
    if input_dir.exists():
        print("Starting processing...")
        summary = processor.process_directory(input_dir, reference_image)
        
        print("\n" + "="*70)
        print("PROCESSING RESULTS:")
        print("="*70)
        print(f"Total photos: {summary.get('total_photos', 0)}")
        print(f"Total groups: {summary.get('total_groups', 0)}")
        print(f"Warehouse length: {summary.get('warehouse_length_m', 0):.1f} m")
    else:
        print(f"Directory not found: {input_dir}")


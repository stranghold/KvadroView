"""
Thermal Ortho Pipeline

Назначение:
- (опционально) открыть Metashape-проект (.psx) и собрать термо-ортомозаик в GeoTIFF
- проанализировать GeoTIFF: экспортировать слой температур в .npy, статистику, hotspots CSV/GeoJSON

Запуск внутри Metashape (рекомендуемо для сборки орто):
  Metashape.exe -r thermal_ortho_pipeline.py -- --project "путь/к/проекту.psx" --out thermal_ortho --build

Запуск вне Metashape (если GeoTIFF уже есть):
  python thermal_ortho_pipeline.py --tiff thermal_ortho/thermal_ortho.tif --out thermal_ortho

Примечания:
- Для GeoJSON координат нужен rasterio. Без него создаётся только CSV (пиксельные координаты)
"""

from pathlib import Path
from typing import Optional
import json
import numpy as np


def build_orthomosaic_with_metashape(project_path: Path, out_tiff: Path, resolution: Optional[float] = None) -> bool:
    try:
        import Metashape  # type: ignore
    except Exception:
        print("Metashape не найден. Пропускаю сборку орто.")
        return False

    try:
        doc = Metashape.app.document
        print(f"Открываю проект: {project_path}")
        doc.open(str(project_path))
        if len(doc.chunks) == 0:
            print("В проекте нет chunk'ов")
            return False
        chunk = doc.chunk

        # Строим орто. Для термо обычно достаточно ElevationData (DEM) либо ModelData; оставим по умолчанию.
        print("Строю ортомозаик...")
        chunk.buildOrthomosaic(
            surface=Metashape.DataSource.ElevationData,
            blending=Metashape.BlendingMode.MosaicBlending,
            fill_holes=True,
            refine_seamlines=True,
            ghosting_filter=False,
        )

        # Экспорт в GeoTIFF. Попросим float32 для сохранения измеряемых величин
        out_tiff.parent.mkdir(parents=True, exist_ok=True)
        print(f"Экспорт в GeoTIFF: {out_tiff}")
        chunk.exportRaster(
            path=str(out_tiff),
            image_format=Metashape.ImageFormatTIFF,
            raster_transform=Metashape.RasterTransformNone,
            save_alpha=False,
            clip_to_boundary=True,
            source_data=Metashape.OrthomosaicData,
            save_grids=False,
            tiff_big=True,
            tiff_compression=Metashape.TiffCompressionNone,
            tiff_overviews=False,
            resolution=resolution if resolution else 0,
            # Pixel type управляется автоматически; Metashape сохранит исходную глубину.
        )
        print("Готово: GeoTIFF создан")
        return out_tiff.exists()
    except Exception as e:
        print(f"ERROR Metashape pipeline: {e}")
        return False


def read_geotiff_array(tiff_path: Path):
    """Читает GeoTIFF как numpy. Ставит transform/CRS если rasterio доступен."""
    transform = None
    crs = None
    try:
        import rasterio  # type: ignore
        with rasterio.open(tiff_path) as ds:
            arr = ds.read(1).astype(np.float32)
            transform = ds.transform
            crs = ds.crs
            return arr, transform, crs
    except Exception as e:
        print(f"rasterio не доступен ({e}). Пробую tifffile без геопривязки...")
        try:
            import tifffile as tiff  # type: ignore
            arr = tiff.imread(str(tiff_path)).astype(np.float32)
            if arr.ndim == 3:
                arr = arr[:, :, 0]
            return arr, None, None
        except Exception as e2:
            raise RuntimeError(f"Не удалось прочитать TIFF: {e2}")


def export_hotspots(arr: np.ndarray, out_csv: Path, out_geojson: Optional[Path], transform=None, top_n: int = 200):
    flat = arr.reshape(-1)
    top_n = min(top_n, flat.size)
    idx = np.argpartition(flat, -top_n)[-top_n:]
    idx = idx[np.argsort(flat[idx])[::-1]]
    h, w = arr.shape

    # CSV (пиксельные координаты)
    import csv
    with open(out_csv, 'w', newline='', encoding='utf-8') as cf:
        wr = csv.writer(cf)
        wr.writerow(['rank', 'x', 'y', 'temperature_c'])
        for r, i in enumerate(idx, 1):
            y, x = divmod(int(i), w)
            wr.writerow([r, x, y, float(arr[y, x])])

    # GeoJSON (если есть геопривязка)
    if out_geojson and transform is not None:
        try:
            from affine import Affine  # type: ignore
            feats = []
            for r, i in enumerate(idx, 1):
                y, x = divmod(int(i), w)
                lon, lat = transform * (x + 0.5, y + 0.5)
                feats.append({
                    "type": "Feature",
                    "properties": {"rank": r, "temperature_c": float(arr[y, x])},
                    "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                })
            fc = {"type": "FeatureCollection", "features": feats}
            with open(out_geojson, 'w', encoding='utf-8') as f:
                json.dump(fc, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"GeoJSON не создан (нет affine/rasterio?): {e}")


def cluster_hot_zones(arr: np.ndarray, transform, threshold: float) -> dict:
    """Простая кластеризация по 4-связности. Возвращает FeatureCollection (bbox-полигоны).
    Площадь в м², если есть transform.
    """
    h, w = arr.shape
    mask = arr >= threshold
    visited = np.zeros_like(mask, dtype=bool)

    # Площадь пикселя
    pixel_area = None
    if transform is not None:
        try:
            # |a*e - b*d|; для север-верх обычно a>0, e<0, b=d=0 ⇒ area = |a*e|
            pixel_area = abs(transform.a * transform.e)
        except Exception:
            pixel_area = None

    def to_world(ix: int, iy: int):
        if transform is None:
            return float(ix), float(iy)
        xw, yw = transform * (ix + 0.5, iy + 0.5)
        return float(xw), float(yw)

    features = []
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or visited[y, x]:
                continue
            # BFS
            q = [(y, x)]
            visited[y, x] = True
            ys = []
            xs = []
            temps = []
            while q:
                cy, cx = q.pop()
                ys.append(cy)
                xs.append(cx)
                temps.append(arr[cy, cx])
                # 4-связность
                for ny, nx in ((cy-1, cx), (cy+1, cx), (cy, cx-1), (cy, cx+1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))

            minx, maxx = min(xs), max(xs)
            miny, maxy = min(ys), max(ys)
            # Геометрия — bbox полигона (просто и надёжно без сторонних либ)
            x0, y0 = to_world(minx, miny)
            x1, y1 = to_world(maxx + 1, miny)
            x2, y2 = to_world(maxx + 1, maxy + 1)
            x3, y3 = to_world(minx, maxy + 1)

            area_px = (maxx - minx + 1) * (maxy - miny + 1)
            # Используем точную площадь: количество пикселей в компоненте
            comp_area_px = len(xs)
            area_m2 = float(comp_area_px * pixel_area) if pixel_area is not None else None
            feat = {
                "type": "Feature",
                "properties": {
                    "pixels": int(comp_area_px),
                    "area_m2": area_m2,
                    "max_c": float(np.max(temps)),
                    "mean_c": float(np.mean(temps)),
                    "min_c": float(np.min(temps)),
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [x0, y0], [x1, y1], [x2, y2], [x3, y3], [x0, y0]
                    ]],
                },
            }
            features.append(feat)

    return {"type": "FeatureCollection", "features": features}


def colorize_to_png(arr: np.ndarray, out_png: Path, vmin: Optional[float] = None, vmax: Optional[float] = None, cmap: str = 'coolwarm'):
    import matplotlib.pyplot as plt
    vmin = float(np.min(arr)) if vmin is None else vmin
    vmax = float(np.max(arr)) if vmax is None else vmax
    norm = (arr - vmin) / (vmax - vmin + 1e-8)
    cm = plt.get_cmap(cmap)
    rgb = (cm(norm)[:, :, :3] * 255).astype(np.uint8)
    from PIL import Image
    Image.fromarray(rgb).save(out_png)


def main():
    import argparse
    p = argparse.ArgumentParser(description='Thermal Ortho Pipeline (Metashape + анализ GeoTIFF)')
    p.add_argument('--project', type=str, default=None, help='Путь к .psx проекту Metashape')
    p.add_argument('--tiff', type=str, default=None, help='Уже собранный термо GeoTIFF')
    p.add_argument('--out', type=str, default='thermal_ortho', help='Выходная директория')
    p.add_argument('--resolution', type=float, default=None, help='Желаемое GSD орто (м/пикс), опционально')
    p.add_argument('--build', action='store_true', help='Собирать орто через Metashape')
    p.add_argument('--cluster', action='store_true', help='Кластеризовать горячие зоны и экспортировать GeoJSON')
    p.add_argument('--thresh', type=float, default=None, help='Порог температуры, °C (если не задан, берём p97)')
    args = p.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(exist_ok=True)
    out_tiff = out_dir / 'thermal_ortho.tif'

    # 1) Сборка орто (опционально)
    if args.build:
        if not args.project:
            raise SystemExit('Укажите --project путь к .psx проекту для сборки')
        ok = build_orthomosaic_with_metashape(Path(args.project), out_tiff, resolution=args.resolution)
        if not ok:
            raise SystemExit('Сборка орто не удалась')
    else:
        if args.tiff:
            out_tiff = Path(args.tiff)
        if not out_tiff.exists():
            raise SystemExit('GeoTIFF не найден. Укажите --tiff или запустите с --build')

    # 2) Аналитика GeoTIFF
    arr, transform, crs = read_geotiff_array(out_tiff)
    np.save(out_dir / 'thermal_ortho.npy', arr.astype(np.float32))
    stats = {
        'min': float(np.min(arr)),
        'max': float(np.max(arr)),
        'mean': float(np.mean(arr)),
        'median': float(np.median(arr)),
        'std': float(np.std(arr)),
        'shape': list(arr.shape),
    }
    with open(out_dir / 'stats.json', 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    export_hotspots(arr, out_dir / 'hotspots.csv', out_dir / 'hotspots.geojson', transform=transform, top_n=500)
    if args.cluster:
        if args.thresh is None:
            # Порог по 97 перцентилю: выделяем реально горячие области
            thr = float(np.percentile(arr, 97))
        else:
            thr = float(args.thresh)
        print(f"Кластеризация горячих зон, порог {thr:.2f}°C...")
        fc = cluster_hot_zones(arr, transform, threshold=thr)
        with open(out_dir / 'hotzones.geojson', 'w', encoding='utf-8') as f:
            json.dump(fc, f, ensure_ascii=False, indent=2)
    colorize_to_png(arr, out_dir / 'thermal_ortho_colored.png')
    print('[OK] Анализ GeoTIFF завершен')


if __name__ == '__main__':
    main()



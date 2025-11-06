"""
Thermal Quick Mosaic (без .psx)

Идея: быстро собрать приблизительный термо-ортомозаик из R-JPEG кадров только по GPS.
Требуется: rasterio, pyproj, exifread, numpy, PIL.
Ограничения: без точной ориентации камеры/DEM — это приблизительное геопозиционирование,
но достаточно для оперативного просмотра и детекции горячих зон.
"""

from pathlib import Path
from typing import Tuple, Optional
import numpy as np
from PIL import Image
import exifread

from dji_thermal_parser import DJIThermalParser
from thermal_ortho_pipeline import export_hotspots, cluster_hot_zones, colorize_to_png


def read_gps(path: Path) -> Optional[Tuple[float, float, float]]:
    try:
        with open(path, 'rb') as f:
            tags = exifread.process_file(f, details=True)
        def parse_gps(values, ref):
            deg = float(values.values[0])
            minu = float(values.values[1])
            sec = float(values.values[2])
            dd = deg + minu/60.0 + sec/3600.0
            if ref.values in ('S', 'W'):
                dd = -dd
            return dd
        if 'GPS GPSLatitude' in tags and 'GPS GPSLatitudeRef' in tags and \
           'GPS GPSLongitude' in tags and 'GPS GPSLongitudeRef' in tags:
            lat = parse_gps(tags['GPS GPSLatitude'], tags['GPS GPSLatitudeRef'])
            lon = parse_gps(tags['GPS GPSLongitude'], tags['GPS GPSLongitudeRef'])
        else:
            return None
        alt = None
        if 'GPS GPSAltitude' in tags:
            alt = float(tags['GPS GPSAltitude'].values[0])
        return (lat, lon, alt if alt is not None else 100.0)
    except Exception:
        return None


def ll_to_utm_proj(lat: float, lon: float):
    from pyproj import CRS
    zone = int((lon + 180) / 6) + 1
    crs = CRS.from_epsg(32600 + zone if lat >= 0 else 32700 + zone)
    return crs


def build_quick_mosaic(input_dir: Path, out_dir: Path, hfov_deg: float = 57.0, vfov_deg: float = 44.0,
                       cluster: bool = True, thresh: Optional[float] = None):
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import Affine
    from pyproj import Transformer

    parser = DJIThermalParser()
    images = sorted(input_dir.glob('*_T.JPG'))
    if not images:
        print('Нет *_T.JPG в входной папке')
        return
    out_dir.mkdir(exist_ok=True)

    # 1) Считать GPS всех кадров
    gps_list = []
    for p in images:
        gps = read_gps(p)
        if gps is None:
            continue
        gps_list.append((p, *gps))
    if not gps_list:
        raise SystemExit('Нет GPS в EXIF — быстрый мозаик невозможен')

    # Выбираем CRS UTM по первому кадру
    first_lat, first_lon = gps_list[0][1], gps_list[0][2]
    proj = ll_to_utm_proj(first_lat, first_lon)
    transformer = Transformer.from_crs('EPSG:4326', proj, always_xy=True)

    # Предварительно оценим GSD и охват
    hfov = np.deg2rad(hfov_deg)
    vfov = np.deg2rad(vfov_deg)
    w_px, h_px = 640, 512
    centers_xy = []
    gsd_list = []
    for p, lat, lon, alt in gps_list:
        x, y = transformer.transform(lon, lat)
        centers_xy.append((x, y, alt))
        width_m = 2.0 * alt * np.tan(hfov / 2.0)
        gsd = width_m / w_px
        gsd_list.append(gsd)
    cell = float(np.median(gsd_list))

    minx = min(x for x, y, a in centers_xy) - w_px * cell
    maxx = max(x for x, y, a in centers_xy) + w_px * cell
    miny = min(y for x, y, a in centers_xy) - h_px * cell
    maxy = max(y for x, y, a in centers_xy) + h_px * cell

    width = int(np.ceil((maxx - minx) / cell))
    height = int(np.ceil((maxy - miny) / cell))
    transform_dst = Affine(cell, 0, minx, 0, -cell, maxy)

    mosaic_sum = np.zeros((height, width), dtype=np.float32)
    mosaic_cnt = np.zeros((height, width), dtype=np.uint16)

    # 2) Репроекция каждого кадра в общую сетку и усреднение
    for (p, lat, lon, alt) in gps_list:
        temps = parser.extract_temperature_array(p)
        if temps is None:
            # fallback от яркости
            img = Image.open(p)
            arr = np.array(img.convert('L'))
            temps = -20.0 + (arr.astype(np.float32) / 255.0) * 70.0
        width_m = 2.0 * alt * np.tan(hfov / 2.0)
        height_m = 2.0 * alt * np.tan(vfov / 2.0)
        px = width_m / w_px
        py = height_m / h_px
        x, y = transformer.transform(lon, lat)
        from rasterio.transform import Affine
        transform_src = Affine(px, 0, x - (w_px * px) / 2.0, 0, -py, y + (h_px * py) / 2.0)

        dst_tmp = np.full((height, width), np.nan, dtype=np.float32)
        reproject(
            source=temps.astype(np.float32),
            destination=dst_tmp,
            src_transform=transform_src,
            src_crs=proj,
            dst_transform=transform_dst,
            dst_crs=proj,
            resampling=Resampling.bilinear,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
        mask = ~np.isnan(dst_tmp)
        mosaic_sum[mask] += dst_tmp[mask]
        mosaic_cnt[mask] += 1

    mosaic = np.full_like(mosaic_sum, np.nan)
    ok = mosaic_cnt > 0
    mosaic[ok] = mosaic_sum[ok] / mosaic_cnt[ok]

    # 3) Сохранение GeoTIFF
    import rasterio
    out_tif = out_dir / 'thermal_quick_ortho.tif'
    with rasterio.open(
        out_tif,
        'w',
        driver='GTiff',
        height=height,
        width=width,
        count=1,
        dtype='float32',
        crs=proj,
        transform=transform_dst,
        nodata=np.nan,
        BIGTIFF='YES',
        compress='DEFLATE',
    ) as ds:
        ds.write(np.nan_to_num(mosaic, nan=np.nan).astype(np.float32), 1)

    # 4) Аналитика
    np.save(out_dir / 'thermal_quick_ortho.npy', mosaic)
    stats = {
        'min': float(np.nanmin(mosaic)),
        'max': float(np.nanmax(mosaic)),
        'mean': float(np.nanmean(mosaic)),
        'median': float(np.nanmedian(mosaic)),
        'std': float(np.nanstd(mosaic)),
        'shape': [int(height), int(width)],
    }
    with open(out_dir / 'stats.json', 'w', encoding='utf-8') as f:
        import json
        json.dump(stats, f, ensure_ascii=False, indent=2)

    export_hotspots(mosaic, out_dir / 'hotspots.csv', out_dir / 'hotspots.geojson', transform=transform_dst, top_n=500)
    if cluster:
        thr = float(np.nanpercentile(mosaic, 97)) if thresh is None else float(thresh)
        fc = cluster_hot_zones(mosaic, transform_dst, thr)
        with open(out_dir / 'hotzones.geojson', 'w', encoding='utf-8') as f:
            import json
            json.dump(fc, f, ensure_ascii=False, indent=2)
    colorize_to_png(mosaic, out_dir / 'thermal_quick_ortho_colored.png')
    print('[OK] Thermal quick mosaic готов:', out_tif)


def main():
    import argparse
    ap = argparse.ArgumentParser(description='Быстрый термо-мозаик без .psx (по GPS)')
    ap.add_argument('--input', type=str, default='UMPSH_new_oblet')
    ap.add_argument('--out', type=str, default='thermal_quick')
    ap.add_argument('--hfov', type=float, default=57.0)
    ap.add_argument('--vfov', type=float, default=44.0)
    ap.add_argument('--cluster', action='store_true')
    ap.add_argument('--thresh', type=float, default=None, help='Порог °C для кластеров (-20..100)')
    args = ap.parse_args()

    build_quick_mosaic(Path(args.input), Path(args.out), hfov_deg=args.hfov, vfov_deg=args.vfov,
                       cluster=args.cluster, thresh=args.thresh)


if __name__ == '__main__':
    main()



"""Análisis determinista de una superficie PC08, sin modelo ni diagnóstico.

Recibe una anotación de superficie revisada manualmente. Conserva la fotografía
original, calcula filtros antes de rotar y usa una transformación rígida solo
para presentar las salidas. Las imágenes privadas deben guardarse en un destino
privado; no se incorporan al sitio público ni al simulador del dashboard.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, __version__ as pillow_version


def save_png(path: Path, array: np.ndarray) -> None:
    Image.fromarray(array).save(path, optimize=True)


def display_scale(array: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, float]:
    """Escala solo de visualización; no convierte la respuesta en probabilidad."""
    upper = max(float(np.percentile(array[valid], 99.5)), 1.0)
    result = np.clip(array.astype(np.float32) * (255.0 / upper), 0, 255).astype(np.uint8)
    return result, upper


def bounded_crop(center, size, image_shape):
    width, height = size
    x = max(0, min(int(center[0] - width / 2), image_shape[1] - width))
    y = max(0, min(int(center[1] - height / 2), image_shape[0] - height))
    return [x, y, x + width, y + height]


def analyze(source: Path, config_path: Path, output: Path) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    output.mkdir(parents=True, exist_ok=True)
    assets = output / "assets"
    assets.mkdir(exist_ok=True)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    rgb = np.asarray(ImageOps.exif_transpose(Image.open(source)).convert("RGB"))
    height, width = rgb.shape[:2]
    reference = np.array(config["reference_size"], dtype=np.float64)
    ratio = np.array([width, height], dtype=np.float64) / reference
    polygon = np.rint(np.asarray(config["surface_polygon"]) * ratio).astype(np.int32)
    if len(polygon) < 3 or np.any(polygon < 0) or np.any(polygon[:, 0] >= width) or np.any(polygon[:, 1] >= height):
        raise ValueError("El polígono debe estar dentro de la fotografía y tener al menos tres puntos.")
    x, y, w, h = cv2.boundingRect(polygon)
    padding = 45
    x0, y0 = max(0, x - padding), max(0, y - padding)
    x1, y1 = min(width, x + w + padding), min(height, y + h + padding)
    crop = rgb[y0:y1, x0:x1].copy()
    local_polygon = polygon - np.array([x0, y0])
    mask = np.zeros(crop.shape[:2], dtype=np.uint8)
    cv2.fillPoly(mask, [local_polygon], 255)
    selected = mask > 0
    filters = config["filters"]
    margin = filters["interior_margin_px"]
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1, 2 * margin + 1))
    interior = cv2.erode(mask, kernel) > 0
    if np.count_nonzero(interior) < 100:
        raise ValueError("La superficie interior es demasiado pequeña para este margen.")
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    # El relleno neutro evita procesar las vetas del granito; el margen interior
    # descarta la respuesta artificial de los filtros junto a la máscara.
    filled = gray.copy()
    filled[~selected] = int(np.median(gray[selected]))
    clahe = cv2.createCLAHE(filters["clahe_clip_limit"], tuple(filters["clahe_grid"])).apply(filled)
    maps = {"original": crop, "gris": gray, "clahe": clahe}
    raw = {}
    descriptions = {
        "original": ("Superficie original", "RGB conservado como referencia. El fondo se oculta mediante una máscara manual aproximada; no se corrige la forma de la hoja."),
        "gris": ("Escala de grises", "Permite observar luminancia y textura. Se conserva RGB aparte porque el color puede ser relevante para hoja quemada."),
        "clahe": ("Contraste local · CLAHE", "Hace más visibles las variaciones locales, pero también puede aumentar ruido, reflejos y diferencias de pulido aceptables."),
    }
    scale_limits = {}
    for size in filters["blackhat_sizes"]:
        name = f"blackhat-{size}"
        response = cv2.morphologyEx(filled, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
        raw[name] = response
        maps[name], scale_limits[name] = display_scale(response, interior)
        descriptions[name] = (f"Detalle oscuro · {size} px", "Black-hat resalta estructuras oscuras locales. Su respuesta también puede provenir de textura normal, suciedad o ruido; no identifica poros ni golpes por sí sola.")
    size = filters["tophat_size"]
    raw["tophat"] = cv2.morphologyEx(filled, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    maps["tophat"], scale_limits["tophat"] = display_scale(raw["tophat"], interior)
    descriptions["tophat"] = (f"Detalle brillante · {size} px", "Top-hat resalta estructuras brillantes pequeñas. Los reflejos especulares y partículas pueden producir respuestas similares.")
    blurred = cv2.GaussianBlur(filled, (0, 0), filters["highpass_sigma"])
    raw["highpass"] = filled.astype(np.float32) - blurred.astype(np.float32)
    maps["highpass"] = np.clip(128 + filters["highpass_display_gain"] * raw["highpass"], 0, 255).astype(np.uint8)
    descriptions["highpass"] = ("Textura · paso alto", "La resta de un desenfoque gaussiano atenúa cambios suaves de iluminación y conserva variaciones finas. Gris medio significa respuesta cero; no elimina reflejos ni recupera detalle perdido.")
    sobel_x = cv2.Sobel(filled, cv2.CV_32F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(filled, cv2.CV_32F, 0, 1, ksize=3)
    raw["gradiente"] = cv2.magnitude(sobel_x, sobel_y)
    maps["gradiente"], scale_limits["gradiente"] = display_scale(raw["gradiente"], interior)
    descriptions["gradiente"] = ("Cambios locales · Sobel", "Muestra cambios de intensidad. Puede responder a rayas de pulido, manchas, límites de reflejos y ruido; no mide altura ni profundidad.")
    maps["bordes"] = cv2.Canny(filled, *filters["canny_thresholds"])
    descriptions["bordes"] = ("Bordes · Canny", "Señales de contraste con umbrales fijos en niveles de gris. Son bordes de imagen, no una medición de ondulado, enconchado o torsión.")
    bright = (gray >= filters["bright_gray_threshold"]) & interior
    near_white = (gray >= filters["near_white_gray_threshold"]) & interior
    glare = crop.copy()
    glare[bright] = (0.35 * glare[bright] + 0.65 * np.array([255, 130, 48])).astype(np.uint8)
    maps["brillo"] = glare
    descriptions["brillo"] = ("Control de captura · brillo alto", f"Naranja = gris ≥ {filters['bright_gray_threshold']} dentro de la región interior. Es un umbral exploratorio de captura, no una etiqueta de quemado ni un criterio de rechazo.")
    # Transformación rígida: escala 1, sin homografía ni deformación de silueta.
    axis = np.asarray(config["alignment_axis"]) * ratio
    angle = math.degrees(math.atan2(*(axis[1] - axis[0])[::-1]))
    ch, cw = mask.shape
    matrix = cv2.getRotationMatrix2D((cw / 2, ch / 2), angle, 1.0)
    cos, sin = abs(matrix[0, 0]), abs(matrix[0, 1])
    rotated_width = math.ceil(ch * sin + cw * cos)
    rotated_height = math.ceil(ch * cos + cw * sin)
    matrix[:, 2] += np.array([rotated_width / 2 - cw / 2, rotated_height / 2 - ch / 2])
    rotated_mask = cv2.warpAffine(mask, matrix, (rotated_width, rotated_height), flags=cv2.INTER_NEAREST)
    rx, ry, rw, rh = cv2.boundingRect(rotated_mask)
    rx0, ry0 = max(0, rx - 16), max(0, ry - 16)
    rx1, ry1 = min(rotated_width, rx + rw + 16), min(rotated_height, ry + rh + 16)
    presentation_mask = rotated_mask[ry0:ry1, rx0:rx1] > 0
    rotated_interior = cv2.warpAffine(interior.astype(np.uint8) * 255, matrix, (rotated_width, rotated_height), flags=cv2.INTER_NEAREST)[ry0:ry1, rx0:rx1]

    def aligned(array, full_surface=False):
        if array.ndim == 2:
            array = cv2.cvtColor(array, cv2.COLOR_GRAY2RGB)
        shown = array.copy()
        shown[~(selected if full_surface else interior)] = [24, 34, 38]
        transformed = cv2.warpAffine(shown, matrix, (rotated_width, rotated_height), flags=cv2.INTER_LINEAR, borderValue=(24, 34, 38))
        return transformed[ry0:ry1, rx0:rx1]

    outputs = []
    aligned_arrays = {}
    for name, array in maps.items():
        shown = aligned(array, full_surface=name in ("original", "gris"))
        aligned_arrays[name] = shown
        file = f"{name}.png"
        save_png(assets / file, shown)
        outputs.append({"id": name, "title": descriptions[name][0], "description": descriptions[name][1], "file": "assets/" + file})
    save_png(assets / "mask.png", rotated_mask[ry0:ry1, rx0:rx1])
    save_png(assets / "interior.png", rotated_interior)
    save_png(assets / "contexto.png", crop)
    overlay = crop.copy()
    overlay[selected] = (0.78 * overlay[selected] + 0.22 * np.array([45, 185, 140])).astype(np.uint8)
    cv2.polylines(overlay, [local_polygon], True, (30, 255, 190), 4)
    save_png(assets / "seleccion.png", overlay)
    # Parches sin rotación ni interpolación; conservan píxeles de la fotografía.
    patches = []
    for patch in config.get("patches", []):
        box = bounded_crop(patch["center"], patch["size"], rgb.shape)
        px0, py0, px1, py1 = box
        local = [px0 - x0, py0 - y0, px1 - x0, py1 - y0]
        lx0, ly0, lx1, ly1 = local
        if lx0 < 0 or ly0 < 0 or lx1 > cw or ly1 > ch:
            raise ValueError(f"El parche {patch['name']} debe estar dentro del recorte.")
        patch_maps = {}
        for name in ["original", "clahe", "blackhat-15", "highpass", "brillo"]:
            patch_file = f"patch-{patch['name']}-{name}.png"
            save_png(assets / patch_file, maps[name][ly0:ly1, lx0:lx1])
            patch_maps[name] = "assets/" + patch_file
        valid_count = int(interior[ly0:ly1, lx0:lx1].sum())
        patches.append({"name": patch["name"], "bbox_original_xyxy": box, "files": patch_maps, "interior_fraction": valid_count / ((px1 - px0) * (py1 - py0))})
        cv2.rectangle(overlay, (lx0, ly0), (lx1, ly1), (255, 175, 55), 3)
        cv2.putText(overlay, patch["name"], (lx0 + 5, ly0 + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 175, 55), 2)
    save_png(assets / "parches-contexto.png", overlay)
    np.savez_compressed(output / "respuestas-nativas.npz", gray=gray, surface_mask=mask, interior_mask=interior.astype(np.uint8), **raw)
    input_pixels = width * height
    stats = {"source_size": [width, height], "source_pixels": input_pixels, "surface_pixels": int(selected.sum()), "interior_pixels": int(interior.sum()), "surface_fraction_of_source": float(selected.sum() / input_pixels), "native_crop_size": [cw, ch], "presentation_size": [rx1 - rx0, ry1 - ry0], "bright_fraction_of_interior": float(bright.sum() / interior.sum()), "near_white_fraction_of_interior": float(near_white.sum() / interior.sum()), "gray_percentiles_interior": [float(v) for v in np.percentile(gray[interior], [1, 50, 99])], "surface_gray_laplacian_variance": float(cv2.Laplacian(filled, cv2.CV_32F)[interior].var())}
    manifest = {"sample_id": config["sample_id"], "source_filename": source.name, "source_sha256": source_hash, "source_original_unchanged": True, "selection_method": config["selection_method"], "scope": "Exploración de preprocesamiento superficial; no entrenamiento, inferencia ni diagnóstico de calidad.", "notes": config["notes"], "stats": stats, "filters": filters, "display_response_scale_p995": scale_limits, "rigid_display_rotation_degrees": angle, "crop_origin_xy": [x0, y0], "surface_polygon_original_xy": polygon.tolist(), "display_affine_matrix": matrix.tolist(), "display_crop_xyxy": [rx0, ry0, rx1, ry1], "filter_computation_space": "Recorte original antes de la rotación; los PNG de parches conservan resolución nativa.", "patches": patches, "outputs": outputs, "software": {"opencv": cv2.__version__, "numpy": np.__version__, "pillow": pillow_version}, "quality_label": None, "trained_model": None}
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_hash:
        raise RuntimeError("La fotografía original cambió durante el análisis.")
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    template = (Path(__file__).parent / "pc08_analysis" / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(manifest, ensure_ascii=False).replace("<", "\\u003c")
    (output / "index.html").write_text(template.replace("__MANIFEST_JSON__", payload), encoding="utf-8")
    # Lámina de comparación: misma escala geométrica para las seis vistas.
    panel_width, panel_height = 1500, 275
    sheet = Image.new("RGB", (panel_width, panel_height * 6 + 90), "#edf1f1")
    draw = ImageDraw.Draw(sheet)
    try:
        title_font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 23)
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 17)
    except OSError:
        title_font = font = ImageFont.load_default()
    draw.text((25, 18), f"PC08 · {source.stem} · exploración de superficie", fill="#1c2b30", font=title_font)
    draw.text((25, 51), "Máscara manual · filtros deterministas · sin etiqueta de defecto confirmada", fill="#5d6e73", font=font)
    for index, name in enumerate(["original", "clahe", "blackhat-15", "tophat", "highpass", "brillo"]):
        row = 90 + index * panel_height
        draw.text((25, row + 8), descriptions[name][0], fill="#1c2b30", font=title_font)
        image = Image.fromarray(aligned_arrays[name])
        image.thumbnail((1450, panel_height - 55))
        sheet.paste(image, ((panel_width - image.width) // 2, row + 44))
    sheet.save(output / "comparacion.png", optimize=True)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.input, args.config, args.output)
    print(json.dumps({"sample": result["sample_id"], "source": result["source_filename"], "stats": result["stats"], "output": str(args.output.resolve())}, ensure_ascii=False))

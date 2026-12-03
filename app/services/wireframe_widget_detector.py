"""
Detector de Cajas y Widgets para Wireframes de Baja Fidelidad
=============================================================
Extrae contenedores y widgets desde imágenes de wireframes mediante Sobel,
dilatación morfológica adaptativa, Non-Maximum Suppression (IoU) y pasada
fina para separar tarjetas hermanas o barras independientes.
"""

from typing import Dict, List, Tuple
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def _extract_wireframe_widgets(image_path: str, max_dim: int = 900) -> Tuple[List[Dict], int, int]:
    """
    Extrae los widgets interactivos y de contenido del wireframe, aplicando:
    1. Detección de bordes Sobel + dilatación morfológica adaptativa.
    2. Non-Maximum Suppression (IoU) para eliminar contornos redundantes/duplicados.
    3. Supresión de contenedores gigantes que envuelven hijos.
    4. Pasada fina sin dilatación para rescatar bloques independientes (ej. barra superior)
       o tarjetas hermanas que se hayan fusionado por márgenes estrechos.
    """
    with Image.open(image_path) as img:
        rgb = img.convert("RGB")
        W, H = rgb.size
        if max(W, H) > max_dim:
            scale = max_dim / float(max(W, H))
            W, H = int(W * scale), int(H * scale)
            rgb = rgb.resize((W, H), Image.Resampling.BILINEAR)
        np_img = np.array(rgb)

    gray = np.dot(np_img[..., :3], [0.2989, 0.5870, 0.1140])
    sx = ndi.sobel(gray, axis=0, mode='constant')
    sy = ndi.sobel(gray, axis=1, mode='constant')
    sobel = np.hypot(sx, sy)

    threshold = np.mean(sobel) + 0.5 * np.std(sobel)
    binary = sobel > threshold
    struct = ndi.generate_binary_structure(2, 2)

    min_area = (W * H) * 0.0012   # Descartar ruido microscópico
    max_area = (W * H) * 0.70     # Descartar lienzo completo

    def boxes_from_mask(mask: np.ndarray) -> List[Dict]:
        labeled, _ = ndi.label(mask)
        raw_boxes = []
        for sl in ndi.find_objects(labeled):
            if sl is None:
                continue
            sy_sl, sx_sl = sl
            bw = float(sx_sl.stop - sx_sl.start)
            bh = float(sy_sl.stop - sy_sl.start)
            area = bw * bh
            if min_area <= area <= max_area and bw >= 24 and bh >= 16:
                raw_boxes.append({
                    'x': float(sx_sl.start),
                    'y': float(sy_sl.start),
                    'w': bw,
                    'h': bh,
                })

        # Non-Maximum Suppression (eliminar duplicados con IoU > 0.50)
        raw_boxes.sort(key=lambda b: b['w'] * b['h'], reverse=True)
        nms_boxes = []
        for b in raw_boxes:
            overlap = False
            for k in nms_boxes:
                x1 = max(b['x'], k['x'])
                y1 = max(b['y'], k['y'])
                x2 = min(b['x'] + b['w'], k['x'] + k['w'])
                y2 = min(b['y'] + b['h'], k['y'] + k['h'])
                inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
                union = (b['w'] * b['h']) + (k['w'] * k['h']) - inter
                iou = inter / union if union > 0 else 0
                if iou > 0.50:
                    overlap = True
                    break
            if not overlap:
                nms_boxes.append(b)
        return nms_boxes

    def contains_child(parent: Dict, child: Dict, tol: float = 6) -> bool:
        return (
            child['x'] >= parent['x'] - tol
            and child['y'] >= parent['y'] - tol
            and child['x'] + child['w'] <= parent['x'] + parent['w'] + tol
            and child['y'] + child['h'] <= parent['y'] + parent['h'] + tol
        )

    def intersection_ratio(a: Dict, b: Dict) -> float:
        x1 = max(a['x'], b['x'])
        y1 = max(a['y'], b['y'])
        x2 = min(a['x'] + a['w'], b['x'] + b['w'])
        y2 = min(a['y'] + a['h'], b['y'] + b['h'])
        inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        min_box_area = min(a['w'] * a['h'], b['w'] * b['h'])
        return inter / min_box_area if min_box_area > 0 else 0.0

    # Paso 1: Detección base con dilatación (mantiene unidos trazos discontinuos y títulos)
    dilated = ndi.binary_dilation(binary, structure=struct, iterations=3)
    nms_3 = boxes_from_mask(dilated)
    clean_widgets = []
    for i, b in enumerate(nms_3):
        is_large_container = (b['w'] > W * 0.45 and b['h'] > H * 0.25)
        children = [j for j, other in enumerate(nms_3) if i != j and contains_child(b, other)]
        if is_large_container and len(children) >= 3:
            continue
        clean_widgets.append(b)

    # Paso 2: Pasada fina sin dilatación para separar tarjetas hermanas pegadas
    # y rescatar barras/bloques independientes absorbidos por el marco exterior
    nms_0 = boxes_from_mask(binary)
    leaf_0 = [b for i, b in enumerate(nms_0) if not any(i != j and contains_child(b, o) for j, o in enumerate(nms_0))]

    card_min_area = (W * H) * 0.008
    refined_widgets = []
    for b3 in clean_widgets:
        sub_cards = [
            b0 for b0 in leaf_0
            if contains_child(b3, b0, tol=8)
            and b0['w'] >= 60
            and b0['h'] >= 45
            and (b0['w'] * b0['h']) >= card_min_area
        ]
        is_disjoint = len(sub_cards) >= 2 and all(
            intersection_ratio(sub_cards[i], sub_cards[j]) < 0.15
            for i in range(len(sub_cards))
            for j in range(i + 1, len(sub_cards))
        )
        if is_disjoint and sum(s['w'] * s['h'] for s in sub_cards) >= 0.60 * (b3['w'] * b3['h']):
            refined_widgets.extend(sub_cards)
            continue
        refined_widgets.append(b3)

    for b0 in leaf_0:
        if any(intersection_ratio(b0, rw) > 0.20 for rw in refined_widgets):
            continue
        if any(contains_child(b0, rw, tol=8) for rw in refined_widgets):
            continue
        if (b0['w'] * b0['h']) >= (W * H) * 0.004 or (b0['w'] >= W * 0.25 and b0['h'] >= 24):
            refined_widgets.append(b0)

    refined_widgets.sort(key=lambda b: (b['y'], b['x']))
    return refined_widgets[:45], W, H

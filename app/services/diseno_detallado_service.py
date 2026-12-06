import json
from starlette.concurrency import run_in_threadpool
from app.services.ai_client import generate_gemini_json, has_configured_api_keys
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException
from app.models.diseno_detallado_model import DisenoDetalladoArchivo, DisenoDetalladoAlerta, DisenoDetalladoChecklistItem, EstadoDiseno, TipoAlerta
from app.models.file_model import Archivo
from app.services import file_service
import uuid
import os
import shutil

UPLOAD_DIR = "uploads/diseno_detallado/"
os.makedirs(UPLOAD_DIR, exist_ok=True)

async def upload_and_analyze_design(db: Session, proyecto_id: int, nodo_id: int, file: UploadFile):
    # Guardar archivo fisicamente
    file_extension = file.filename.split(".")[-1] if "." in file.filename else "png"
    file_name = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(UPLOAD_DIR, file_name)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Registrar archivo en DB con respaldo binario
    db_archivo = Archivo(
        proyecto_id=proyecto_id,
        fase_id=4,
        contexto_tipo="diseno_detallado",
        nombre_original=file.filename,
        ruta_almacenamiento=file_path,
        mime_type=file.content_type,
        tamano_bytes=os.path.getsize(file_path),
        subido_por=file_service.resolve_uploader_user_id(db, proyecto_id)
    )
    db.add(db_archivo)
    db.commit()
    db.refresh(db_archivo)
    file_service.save_archivo_contenido(db, db_archivo.id, file_path)

    # Eliminar disenio anterior si existe para este nodo
    existing_diseno = db.query(DisenoDetalladoArchivo).filter(DisenoDetalladoArchivo.nodo_id == nodo_id).first()
    if existing_diseno:
        db.delete(existing_diseno)
        db.commit()

    # Registrar Diseno
    db_diseno = DisenoDetalladoArchivo(
        nodo_id=nodo_id,
        archivo_id=db_archivo.id,
        estado=EstadoDiseno.en_revision
    )
    db.add(db_diseno)
    db.commit()
    db.refresh(db_diseno)

    # Analisis optimizado de IA con tokens de la Fase 3
    try:
        await simulate_ai_analysis(db, db_diseno.id, proyecto_id, file_path, nodo_id=nodo_id)
    except Exception as e:
        import traceback
        traceback.print_exc()
    
    db.refresh(db_diseno)
    return db_diseno

def _pick_sample_hexes(colors, keywords, limit: int = 3):
    matched = []
    for c in colors:
        uso_lower = (c.uso or "").lower()
        if any(kw in uso_lower for kw in keywords):
            if c.hex_code and c.hex_code not in matched:
                matched.append(c.hex_code.upper())
        if len(matched) >= limit:
            break
    return matched


def _build_phase3_validation_criteria(db: Session, proyecto_id: int, nodo_id: int = None):
    from app.models.diseno_visual_model import ColorItem, TypographyItem, DisenoVisualConfig, IconItem
    from app.models.diseno_conceptual_model import NodoPantalla, Wireframe

    colores = db.query(ColorItem).filter(ColorItem.proyecto_id == proyecto_id).order_by(ColorItem.orden).all()
    tipografias = db.query(TypographyItem).filter(TypographyItem.proyecto_id == proyecto_id).order_by(TypographyItem.orden).all()
    iconos = db.query(IconItem).filter(IconItem.proyecto_id == proyecto_id).all()
    config = db.query(DisenoVisualConfig).filter(DisenoVisualConfig.proyecto_id == proyecto_id).first()

    preguntas = []
    tokens_resumen = []

    if colores:
        for c in colores:
            tokens_resumen.append(f"- Color {c.uso} ({c.nombre}): {c.hex_code}")

        brand_hexes = _pick_sample_hexes(
            colores,
            ("principal", "primario", "primary", "secundario", "secondary", "acento", "accent", "terciario", "tertiary"),
            limit=3,
        )
        if not brand_hexes:
            brand_hexes = [c.hex_code.upper() for c in colores[:3] if c.hex_code]
        brand_ref = f" ({', '.join(brand_hexes)})" if brand_hexes else ""
        preguntas.append(f"Colores de marca y acento fieles a la paleta de Fase 3{brand_ref}, sin tonos ajenos")

        surface_hexes = _pick_sample_hexes(
            colores,
            ("fondo", "background", "superficie", "surface", "texto", "text"),
            limit=3,
        )
        surface_ref = f" ({', '.join(surface_hexes)})" if surface_hexes else ""
        preguntas.append(f"Fondos, superficies y contraste de texto coherentes con la guía{surface_ref}")

        semantic_hexes = _pick_sample_hexes(
            colores,
            ("error", "danger", "peligro", "éxito", "exito", "success", "advertencia", "warning", "info", "borde", "outline", "divider"),
            limit=3,
        )
        if semantic_hexes:
            preguntas.append(f"Colores semánticos y de borde fieles a Fase 3 ({', '.join(semantic_hexes)})")
    else:
        preguntas.append("Colores de marca y acento coherentes entre sí, sin tonos improvisados")
        preguntas.append("Fondos, superficies y textos con contraste legible y consistente")

    if config:
        preguntas.append(f"Familias tipográficas oficiales ({config.fuente_principal} / {config.fuente_secundaria}), sin fuentes externas")
        tokens_resumen.append(f"- Fuente principal: {config.fuente_principal}, Fuente secundaria: {config.fuente_secundaria}")
    else:
        preguntas.append("Familias tipográficas consistentes y sin fuentes externas fuera de guía")

    if tipografias:
        for t in tipografias:
            fuente_nom = config.fuente_principal if (config and t.tipo_fuente == "Principal") else (config.fuente_secundaria if config else "Roboto")
            tokens_resumen.append(f"- Tipografía {t.estilo}: {t.tamano_px}px ({fuente_nom}, {t.peso}, interlineado {t.interlineado})")

        heading_kw = ("display", "h1", "h2", "h3", "h4", "título", "titulo", "subtítulo", "subtitulo", "encabezado", "title", "heading")
        body_kw = ("cuerpo", "body", "párrafo", "parrafo", "botón", "boton", "button", "etiqueta", "label", "caption", "micro", "overline", "text")

        headings = [t for t in tipografias if any(k in (t.estilo or "").lower() for k in heading_kw)]
        body_styles = [t for t in tipografias if any(k in (t.estilo or "").lower() for k in body_kw)]

        if headings:
            h_sample = ", ".join([f"{t.estilo} {t.tamano_px}px" for t in headings[:3]])
            preguntas.append(f"Jerarquía de encabezados fiel a la escala de Fase 3 ({h_sample})")
        if body_styles:
            b_sample = ", ".join([f"{t.estilo} {t.tamano_px}px" for t in body_styles[:3]])
            preguntas.append(f"Texto de cuerpo, etiquetas y botones legibles según escala ({b_sample})")
        if not headings and not body_styles:
            t_sample = ", ".join([f"{t.estilo} {t.tamano_px}px" for t in tipografias[:3]])
            preguntas.append(f"Escala y jerarquía tipográfica fiel a Fase 3 ({t_sample})")
    else:
        preguntas.append("Jerarquía tipográfica clara entre títulos, subtítulos y cuerpo de texto")

    if config:
        preguntas.append(f"Iconografía uniforme ({config.libreria_iconos}, estilo {config.estilo_iconos}, grosor {config.grosor_iconos}px)")
        preguntas.append(
            f"Espaciado múltiplo de {config.escala_espaciado_base}px y alineación en grilla ({config.grid_columnas} col, gutter {config.grid_gutter}px)"
        )
        preguntas.append(
            f"Radios de borde consistentes ({config.radio_borde_base}px) en tarjetas, inputs y botones"
        )
        tokens_resumen.append(f"- Iconos: librería {config.libreria_iconos}, estilo {config.estilo_iconos}, grosor {config.grosor_iconos}px")
        tokens_resumen.append(
            f"- Espaciado base: {config.escala_espaciado_base}px, grilla {config.grid_columnas} columnas (gutter {config.grid_gutter}px), radio base {config.radio_borde_base}px"
        )
    else:
        preguntas.append("Iconografía con estilo y grosor uniforme en toda la pantalla")
        preguntas.append("Espaciado y alineación en grilla consistentes en toda la pantalla")
        preguntas.append("Radios de borde uniformes en tarjetas, inputs y botones")

    if iconos:
        icon_names = ", ".join([ic.nombre for ic in iconos[:4]])
        suffix = f": {icon_names}" if icon_names else ""
        preguntas.append(f"Integración coherente de íconos personalizados de Fase 3 ({len(iconos)}{suffix})")
        tokens_resumen.append(f"- Íconos personalizados en Fase 3 ({len(iconos)}): {', '.join([ic.nombre for ic in iconos[:8]])}")

    if nodo_id is not None:
        nodo = db.query(NodoPantalla).filter(NodoPantalla.id == nodo_id).first()
        wf = db.query(Wireframe).filter(Wireframe.nodo_id == nodo_id).first()
        if nodo:
            tokens_resumen.append(f"- Pantalla en evaluación: {nodo.nombre}")
            if nodo.descripcion:
                tokens_resumen.append(f"- Propósito de la pantalla (Fase 2): {nodo.descripcion[:350]}")
        if wf:
            preguntas.append("Distribución de bloques fiel al wireframe estructural definido en Fase 2")

    preguntas = [p[:250] for p in preguntas]
    return preguntas, tokens_resumen


def _hex_to_rgb(hex_code: str):
    h = (hex_code or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return None


def _analyze_image_palette_deterministically(file_path: str, colores) -> dict:
    """Mide colores dominantes reales de la imagen y los contrasta determinísticamente contra Fase 3."""
    try:
        import numpy as np
        from PIL import Image

        with Image.open(file_path) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail((220, 220))
            arr = np.array(rgb, dtype=np.int32).reshape(-1, 3)

        # Cuantización en pasos de 16 para agrupar tonos idénticos / anti-aliasing
        q = np.clip((arr // 16) * 16 + 8, 0, 255)
        packed = (q[:, 0] << 16) + (q[:, 1] << 8) + q[:, 2]
        unique_vals, counts = np.unique(packed, return_counts=True)
        order = np.argsort(-counts)
        total_px = float(len(arr))

        dominant = []
        chromatic_pct = 0.0
        for val in unique_vals[order][:14]:
            idx = int(val)
            r, g, b = (idx >> 16) & 255, (idx >> 8) & 255, idx & 255
            pct = float(counts[unique_vals == val][0]) / total_px * 100.0
            sat = max(r, g, b) - min(r, g, b)
            if sat >= 28:
                chromatic_pct += pct
            dominant.append({
                "hex": f"#{r:02X}{g:02X}{b:02X}",
                "rgb": (r, g, b),
                "pct": round(pct, 1),
                "is_chromatic": sat >= 28,
            })

        palette_rgb = []
        for c in colores or []:
            rgb_t = _hex_to_rgb(c.hex_code)
            if rgb_t:
                palette_rgb.append((c.hex_code.upper(), c.uso or "", rgb_t))

        matched_tokens = []
        off_palette_chromatic = []
        if palette_rgb:
            for d in dominant:
                r1, g1, b1 = d["rgb"]
                best_hex, best_uso, best_dist = None, None, 999.0
                for p_hex, p_uso, (r2, g2, b2) in palette_rgb:
                    dist = ((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2) ** 0.5
                    if dist < best_dist:
                        best_dist = dist
                        best_hex, best_uso = p_hex, p_uso
                if best_dist <= 62 and best_hex not in matched_tokens:
                    matched_tokens.append(best_hex)
                elif d["is_chromatic"] and d["pct"] >= 1.2 and best_dist > 78:
                    off_palette_chromatic.append(f"{d['hex']} ({d['pct']}%)")

        has_chromatic_palette = any(
            rgb_t and (max(rgb_t) - min(rgb_t)) >= 28 for _, _, rgb_t in palette_rgb
        )
        is_grayscale_image = chromatic_pct < 1.0

        return {
            "is_grayscale_image": is_grayscale_image,
            "has_chromatic_palette": has_chromatic_palette,
            "matched_tokens": matched_tokens[:6],
            "off_palette_chromatic": off_palette_chromatic[:4],
            "dominant_summary": ", ".join(f"{d['hex']} ({d['pct']}%)" for d in dominant[:6]),
        }
    except Exception:
        return {}


async def simulate_ai_analysis(db: Session, diseno_id: int, proyecto_id: int, file_path: str, nodo_id: int = None):
    from app.models.diseno_visual_model import ColorItem

    preguntas, tokens_resumen = _build_phase3_validation_criteria(db, proyecto_id, nodo_id=nodo_id)
    colores = db.query(ColorItem).filter(ColorItem.proyecto_id == proyecto_id).order_by(ColorItem.orden).all()
    color_report = _analyze_image_palette_deterministically(file_path, colores)

    indexed_criteria = [{"id": str(i), "criterio": p} for i, p in enumerate(preguntas)]

    color_report_text = ""
    if color_report:
        color_report_text = (
            f"\nMEDICIÓN CROMÁTICA OBJETIVA DE LA IMAGEN (Python/RGB):\n"
            f"- Tonos dominantes detectados: {color_report.get('dominant_summary', 'N/A')}\n"
            f"- Escala de grises sin color: {'SÍ' if color_report.get('is_grayscale_image') else 'NO'}\n"
            f"- Coincidencias con tokens de Fase 3: {', '.join(color_report.get('matched_tokens') or ['Ninguna'])}\n"
            f"- Tonos cromáticos ajenos a la paleta: {', '.join(color_report.get('off_palette_chromatic') or ['Ninguno'])}\n"
        )

    if has_configured_api_keys():
        try:
            prompt = f'''Eres un auditor determinista y riguroso de Design Systems UI/UX.
Tu misión es verificar si el prototipo visual de la imagen respeta los lineamientos definidos en la Fase 3 del framework STYLE, sin introducir colores, fuentes o estilos ajenos.

SISTEMA DE DISEÑO DEL PROYECTO (TOKENS OFICIALES DE FASE 3):
{chr(10).join(tokens_resumen) if tokens_resumen else "Sistema de diseño estándar: Colores corporativos, jerarquía tipográfica 16/24px, grilla de 8px."}
{color_report_text}
LISTA NUMERADA DE CRITERIOS DE VALIDACIÓN:
{json.dumps(indexed_criteria, ensure_ascii=False, indent=2)}

INSTRUCCIONES CLAVE DE EVALUACIÓN (SÉ CONSISTENTE Y DETERMINISTA):
1. La imagen adjunta ES el archivo de prototipo ya cargado por el usuario en el sistema. NUNCA generes alertas diciendo que falta cargar un archivo, que el lienzo está vacío, que no hay prototipo subido o que el cumplimiento es "0 de 0".
2. IMPORTANTE: Una pantalla específica NO está obligada a usar todos los tokens del sistema a la vez. Evalúa si lo que SÍ aparece visible en pantalla corresponde a lo establecido en Fase 3 y NO usa estilos distintos o ajenos.
3. Usa la MEDICIÓN CROMÁTICA OBJETIVA anterior como base firme para los criterios de color (no inventes discrepancias de color si no hay tonos cromáticos ajenos ni contradigas la escala de grises).
4. Si la imagen es un boceto en escala de grises y la Fase 3 define paleta cromática, marca como "rechazado" los criterios de paleta de marca/superficies correspondientes y genera una alerta clara.
5. Para cada ID numérico ("0", "1", ...), devuelve exactamente "aprobado" o "rechazado" en el objeto "checklist".
6. Si el diseño cumple correctamente, devuelve "alertas": [].
7. Devuelve ÚNICAMENTE un objeto JSON válido:
{{
  "alertas": [
    {{
      "tipo": "error|warning|info",
      "elemento": "Nombre del componente o sección",
      "mensaje": "Descripción breve y clara de la discrepancia visual observada",
      "detectado": "Valor o estilo encontrado en la imagen",
      "esperado": "Valor o token esperado según la guía visual de Fase 3"
    }}
  ],
  "checklist": {{
    "0": "aprobado|rechazado"
  }}
}}'''

            data = await run_in_threadpool(
                generate_gemini_json,
                prompt,
                [file_path],
                0.0,
            )

            invalid_alert_phrases = (
                "lienzo central se encuentra vacío",
                "lienzo central está vacío",
                "no se ha cargado ningún archivo",
                "falta cargar un prototipo",
                "0 de 0",
                "espera de un prototipo",
            )
            for al in data.get("alertas", []):
                msg_text = (al.get("mensaje", "") or "").strip()
                msg_lower = msg_text.lower()
                if not msg_text or any(p in msg_lower for p in invalid_alert_phrases):
                    continue
                alerta = DisenoDetalladoAlerta(
                    diseno_archivo_id=diseno_id,
                    tipo=al.get("tipo", "info"),
                    elemento=al.get("elemento", "Elemento UI"),
                    mensaje=msg_text,
                    detectado=al.get("detectado", ""),
                    esperado=al.get("esperado", "")
                )
                db.add(alerta)

            checklist_res = data.get("checklist", {}) or {}
            for idx, p in enumerate(preguntas):
                estado = checklist_res.get(str(idx)) or checklist_res.get(p) or "pendiente"
                # Anclaje determinista si la imagen es puramente escala de grises con paleta cromática en Fase 3
                if (
                    color_report.get("is_grayscale_image")
                    and color_report.get("has_chromatic_palette")
                    and ("marca y acento" in p.lower() or "fondos, superficies" in p.lower())
                ):
                    estado = "rechazado"
                if estado not in ("aprobado", "rechazado", "pendiente"):
                    estado = "pendiente"
                check = DisenoDetalladoChecklistItem(
                    diseno_archivo_id=diseno_id,
                    pregunta=p,
                    estado=estado
                )
                db.add(check)

            db.commit()
            return
        except Exception:
            import traceback
            with open("ai_error.log", "w") as f_err:
                traceback.print_exc(file=f_err)
            db.rollback()

    # Fallback determinista si no hay Gemini o si falló
    for p in preguntas:
        db.add(DisenoDetalladoChecklistItem(diseno_archivo_id=diseno_id, pregunta=p, estado="pendiente"))
    db.commit()


async def revalidate_design(db: Session, proyecto_id: int, nodo_id: int):
    diseno = get_screen_design(db, nodo_id)
    if not diseno:
        raise HTTPException(status_code=404, detail="Diseño no encontrado")

    file_path = file_service.ensure_archivo_on_disk(db, diseno.archivo) or (
        diseno.archivo.ruta_almacenamiento if diseno.archivo else None
    )
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Archivo de diseño no encontrado en el servidor")

    db.query(DisenoDetalladoAlerta).filter(DisenoDetalladoAlerta.diseno_archivo_id == diseno.id).delete()
    db.query(DisenoDetalladoChecklistItem).filter(DisenoDetalladoChecklistItem.diseno_archivo_id == diseno.id).delete()
    db.commit()

    await simulate_ai_analysis(db, diseno.id, proyecto_id, file_path, nodo_id=nodo_id)

    all_items = db.query(DisenoDetalladoChecklistItem).filter(
        DisenoDetalladoChecklistItem.diseno_archivo_id == diseno.id
    ).all()
    if all_items and all(c.estado in ("aprobado", "aceptado") for c in all_items):
        diseno.estado = EstadoDiseno.verificado
    else:
        diseno.estado = EstadoDiseno.en_revision
    db.commit()
    db.refresh(diseno)
    return diseno

def get_screen_design(db: Session, nodo_id: int):
    return db.query(DisenoDetalladoArchivo).filter(DisenoDetalladoArchivo.nodo_id == nodo_id).first()

def delete_design(db: Session, nodo_id: int):
    diseno = db.query(DisenoDetalladoArchivo).filter(DisenoDetalladoArchivo.nodo_id == nodo_id).first()
    if diseno:
        db.delete(diseno)
        db.commit()
        return True
    return False

"""
Servicio de Recomendación Inteligente de Layout (Paso 4: Espaciado, Forma y Grids)
==================================================================================
Calcula recomendaciones y evalúa la coherencia de una configuración de layout
de forma determinista y trazable a partir de los datos reales del proyecto:
  - Proyecto (plataforma, nivel de diseño objetivo)
  - Diseño Visual (arquetipo, baseline_grid_step, escala_base, fuente_principal,
    estilo_iconos, tema claro/oscuro desde colores)
  - Fase 2 (métricas multicriterio reales de wireframes si existen: DE, UN, SI)
"""

from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.project_model import Proyecto
from app.models.diseno_visual_model import DisenoVisualConfig, ColorItem
from app.models.diseno_conceptual_model import NodoPantalla, Wireframe, WireframeEvaluacion


# Perfil morfológico resumido: (categoria, serifness [0..1], geometry [0..1], decorativeness [0..1])
_FONT_MORPHOLOGY: Dict[str, Tuple[str, float, float, float]] = {
    "inter": ("Sans-Serif Neutra", 0.0, 0.50, 0.10),
    "roboto": ("Sans-Serif Neutra", 0.0, 0.55, 0.10),
    "open sans": ("Sans-Serif Humanista", 0.0, 0.75, 0.15),
    "lato": ("Sans-Serif Humanista", 0.0, 0.70, 0.20),
    "work sans": ("Sans-Serif Neutra", 0.0, 0.45, 0.20),
    "plus jakarta sans": ("Sans-Serif Geométrica", 0.0, 0.25, 0.25),
    "dm sans": ("Sans-Serif Geométrica", 0.0, 0.20, 0.20),
    "montserrat": ("Sans-Serif Geométrica", 0.0, 0.15, 0.35),
    "poppins": ("Sans-Serif Geométrica", 0.0, 0.10, 0.30),
    "nunito": ("Sans-Serif Geométrica", 0.0, 0.20, 0.35),
    "quicksand": ("Sans-Serif Geométrica", 0.0, 0.15, 0.40),
    "outfit": ("Sans-Serif Geométrica", 0.0, 0.15, 0.30),
    "rubik": ("Sans-Serif Geométrica", 0.0, 0.25, 0.30),
    "space grotesk": ("Sans-Serif Geométrica", 0.0, 0.20, 0.45),
    "jetbrains mono": ("Monospace", 0.0, 0.35, 0.25),
    "playfair display": ("Serif", 1.0, 0.65, 0.75),
    "merriweather": ("Serif", 0.9, 0.70, 0.40),
    "lora": ("Serif", 0.9, 0.75, 0.50),
    "oswald": ("Display", 0.0, 0.30, 0.80),
}

# Parámetros base por arquetipo de GUI
_ARCHETYPE_PROFILES: Dict[str, Dict[str, Any]] = {
    "dashboard": {
        "label": "Dashboard / Datos",
        "density": "compact",
        "spacing_target": 8,
        "gutter_target": 16,
        "columns_desktop": 12,
        "radius_target": 4,
    },
    "tech": {
        "label": "Tech / Developer",
        "density": "compact",
        "spacing_target": 8,
        "gutter_target": 16,
        "columns_desktop": 12,
        "radius_target": 4,
    },
    "saas": {
        "label": "SaaS / Aplicación Web",
        "density": "balanced",
        "spacing_target": 8,
        "gutter_target": 16,
        "columns_desktop": 12,
        "radius_target": 8,
    },
    "minimalist": {
        "label": "Minimalista",
        "density": "relaxed",
        "spacing_target": 12,
        "gutter_target": 24,
        "columns_desktop": 12,
        "radius_target": 4,
    },
    "editorial": {
        "label": "Editorial / Contenido",
        "density": "relaxed",
        "spacing_target": 12,
        "gutter_target": 24,
        "columns_desktop": 12,
        "radius_target": 0,
    },
    "friendly": {
        "label": "Amigable / Consumo",
        "density": "relaxed",
        "spacing_target": 12,
        "gutter_target": 24,
        "columns_desktop": 12,
        "radius_target": 12,
    },
}


def _hex_luminance(hex_code: str) -> Optional[float]:
    if not hex_code or not isinstance(hex_code, str):
        return None
    cleaned = hex_code.strip().lstrip("#")
    if len(cleaned) != 6:
        return None
    try:
        r = int(cleaned[0:2], 16) / 255.0
        g = int(cleaned[2:4], 16) / 255.0
        b = int(cleaned[4:6], 16) / 255.0
    except ValueError:
        return None
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _detect_theme_mode(colores: List[ColorItem]) -> str:
    for col in colores:
        uso = (col.uso or "").lower()
        token = (col.token_name or "").lower()
        if uso in ("fondo", "background", "superficie", "surface") or "background" in token or ".surface" in token:
            lum = _hex_luminance(col.hex_code)
            if lum is not None:
                return "dark" if lum < 0.35 else "light"
    return "light"


def _extract_wireframe_metrics(db: Session, proyecto_id: int) -> Optional[Dict[str, float]]:
    evaluaciones = (
        db.query(WireframeEvaluacion)
        .join(Wireframe, Wireframe.id == WireframeEvaluacion.wireframe_id)
        .join(NodoPantalla, NodoPantalla.id == Wireframe.nodo_id)
        .filter(NodoPantalla.proyecto_id == proyecto_id)
        .all()
    )
    de_vals: List[float] = []
    un_vals: List[float] = []
    si_vals: List[float] = []

    for ev in evaluaciones:
        mc = ev.multicriteria_result or {}
        metricas = mc.get("metricas") if isinstance(mc, dict) else None
        if not isinstance(metricas, dict):
            continue
        if isinstance(metricas.get("DE"), (int, float)):
            de_vals.append(float(metricas["DE"]))
        if isinstance(metricas.get("UN"), (int, float)):
            un_vals.append(float(metricas["UN"]))
        if isinstance(metricas.get("SI"), (int, float)):
            si_vals.append(float(metricas["SI"]))

    if not de_vals and not un_vals:
        return None

    return {
        "count": len(evaluaciones),
        "avg_density": round(sum(de_vals) / len(de_vals), 3) if de_vals else 0.0,
        "avg_uniformity": round(sum(un_vals) / len(un_vals), 3) if un_vals else 0.0,
        "avg_simplicity": round(sum(si_vals) / len(si_vals), 3) if si_vals else 0.0,
    }


def _snap_to_step(value: int, step: int, minimum: int, maximum: int) -> int:
    snapped = int(round(value / step) * step)
    return max(minimum, min(maximum, snapped))


def _snap_gutter_option(value: int) -> int:
    options = (8, 16, 24)
    return min(options, key=lambda opt: abs(opt - value))


def _build_context(db: Session, proyecto: Proyecto) -> Dict[str, Any]:
    config = db.query(DisenoVisualConfig).filter(DisenoVisualConfig.proyecto_id == proyecto.id).first()
    colores = db.query(ColorItem).filter(ColorItem.proyecto_id == proyecto.id).all()
    wf_metrics = _extract_wireframe_metrics(db, proyecto.id)

    arquetipo = (config.arquetipo if config and config.arquetipo else "saas").lower()
    if arquetipo not in _ARCHETYPE_PROFILES:
        arquetipo = "saas"

    fuente = (config.fuente_principal if config and config.fuente_principal else "Inter").strip()
    morph = _FONT_MORPHOLOGY.get(fuente.lower(), ("Sans-Serif Neutra", 0.0, 0.50, 0.20))

    baseline_step = config.baseline_grid_step if config and config.baseline_grid_step in (4, 8) else 4
    escala_base = config.escala_base if config and config.escala_base else 16
    estilo_iconos = (config.estilo_iconos if config and config.estilo_iconos else "Lineal").strip()
    plataforma = (proyecto.plataforma or "Web").strip()
    nivel_objetivo = proyecto.nivel_diseno_objetivo.value if proyecto.nivel_diseno_objetivo else "medio"
    theme_mode = _detect_theme_mode(colores)

    return {
        "proyecto_id": proyecto.id,
        "plataforma": plataforma,
        "nivel_diseno_objetivo": nivel_objetivo,
        "arquetipo": arquetipo,
        "arquetipo_label": _ARCHETYPE_PROFILES[arquetipo]["label"],
        "baseline_grid_step": baseline_step,
        "escala_base": escala_base,
        "fuente_principal": fuente,
        "font_category": morph[0],
        "font_serifness": morph[1],
        "font_geometry": morph[2],
        "font_decorativeness": morph[3],
        "estilo_iconos": estilo_iconos,
        "theme_mode": theme_mode,
        "wireframe_metrics": wf_metrics,
        "current_config": {
            "escala_espaciado_base": config.escala_espaciado_base if config and config.escala_espaciado_base is not None else 8,
            "radio_borde_base": config.radio_borde_base if config and config.radio_borde_base is not None else 8,
            "grid_columnas": config.grid_columnas if config and config.grid_columnas is not None else 12,
            "grid_gutter": config.grid_gutter if config and config.grid_gutter is not None else 16,
        },
    }


def _compute_recommended_values(ctx: Dict[str, Any]) -> Dict[str, int]:
    profile = _ARCHETYPE_PROFILES[ctx["arquetipo"]]
    baseline = ctx["baseline_grid_step"]
    escala_base = ctx["escala_base"]
    plataforma_lower = ctx["plataforma"].lower()
    wf = ctx["wireframe_metrics"]

    # 1. Espaciado base alineado al baseline tipográfico + arquetipo + densidad de Fase 2
    spacing_target = profile["spacing_target"]
    if escala_base >= 18 and spacing_target < 12:
        spacing_target += baseline
    if wf and wf.get("avg_density", 1.0) < 0.55:
        spacing_target += baseline

    escala_espaciado = _snap_to_step(spacing_target, baseline, baseline, 24)

    # 2. Columnas según plataforma y densidad
    is_mobile = any(k in plataforma_lower for k in ("mobile", "móvil", "movil", "android", "ios"))
    if is_mobile:
        grid_columnas = 8
    elif ctx["arquetipo"] == "dashboard" and ctx["nivel_diseno_objetivo"] == "alto":
        grid_columnas = 16
    else:
        grid_columnas = 12

    # 3. Gutter acoplado al espaciado base y al tema (claro/oscuro)
    raw_gutter = escala_espaciado * 2
    if ctx["theme_mode"] == "dark" or (wf and wf.get("avg_density", 1.0) < 0.55):
        raw_gutter = max(raw_gutter, 24)
    grid_gutter = _snap_gutter_option(raw_gutter)

    # 4. Radio de borde por morfología tipográfica + arquetipo + iconos
    radius = profile["radius_target"]
    if ctx["font_serifness"] >= 0.7 or ctx["font_decorativeness"] >= 0.7:
        radius = min(radius, 4)
    elif ctx["font_geometry"] <= 0.25:
        if ctx["arquetipo"] in ("friendly", "saas"):
            radius = max(radius, 8)
        elif ctx["arquetipo"] == "editorial":
            radius = max(radius, 4)
    if "relleno" in ctx["estilo_iconos"].lower() and radius == 0:
        radius = 4
    radio_borde = _snap_to_step(radius, 4, 0, 16)

    return {
        "escala_espaciado_base": escala_espaciado,
        "radio_borde_base": radio_borde,
        "grid_columnas": grid_columnas,
        "grid_gutter": grid_gutter,
    }


def _axis_status(score: int) -> str:
    if score >= 85:
        return "optimal"
    if score >= 65:
        return "acceptable"
    return "warning"


def _evaluate_candidate(
    candidate: Dict[str, int],
    recommended: Dict[str, int],
    ctx: Dict[str, Any],
) -> Tuple[int, List[Dict[str, Any]]]:
    spacing = candidate["escala_espaciado_base"]
    radius = candidate["radio_borde_base"]
    columns = candidate["grid_columnas"]
    gutter = candidate["grid_gutter"]
    baseline = ctx["baseline_grid_step"]

    # Eje 1: Ritmo vertical & baseline
    rhythm_score = 100
    if spacing % baseline != 0:
        rhythm_score -= 35
    elif spacing % 4 != 0:
        rhythm_score -= 20
    if gutter % 4 != 0:
        rhythm_score -= 15
    if spacing > ctx["escala_base"] * 2:
        rhythm_score -= 15
    rhythm_score = max(25, min(100, rhythm_score))
    rhythm_rationale = (
        f"Espaciado {spacing}px {'es' if spacing % baseline == 0 else 'no es'} múltiplo de tu baseline ({baseline}px)."
    )

    # Eje 2: Densidad funcional (arquetipo + Fase 2)
    diff_spacing = abs(spacing - recommended["escala_espaciado_base"])
    density_score = max(35, 100 - diff_spacing * 6)
    wf = ctx["wireframe_metrics"]
    if wf and wf.get("avg_density", 1.0) < 0.55 and spacing < 8:
        density_score = min(density_score, 60)
        density_rationale = (
            f"Tus wireframes ya tienen alta ocupación (DE={wf['avg_density']:.2f}); {spacing}px puede saturar la lectura."
        )
    else:
        density_rationale = (
            f"Espaciado {spacing}px frente al óptimo {recommended['escala_espaciado_base']}px para {ctx['arquetipo_label']}."
        )

    # Eje 3: Armonía morfológica (tipografía + iconos + radio)
    if radius >= 999:
        morph_score = 70 if ctx["font_serifness"] < 0.5 else 45
        morph_rationale = (
            f"Borde Pill (999px) funciona en botones, pero puede ser excesivo para contenedores con '{ctx['fuente_principal']}'."
        )
    else:
        diff_radius = abs(radius - recommended["radio_borde_base"])
        morph_score = max(40, 100 - diff_radius * 5)
        if radius % 4 != 0 and radius != 0:
            morph_score = max(35, morph_score - 15)
        morph_rationale = (
            f"Radio {radius}px vs. sugerido {recommended['radio_borde_base']}px para '{ctx['fuente_principal']}' ({ctx['font_category']}) en {ctx['arquetipo_label']}."
        )

    # Eje 4: Ergonomía de plataforma & acoplamiento de grilla
    ergo_score = 100
    if columns != recommended["grid_columnas"]:
        ergo_score -= 15
    if gutter != recommended["grid_gutter"]:
        ergo_score -= 15
    if spacing > 0 and gutter % spacing != 0 and spacing % gutter != 0:
        ergo_score -= 10
    ergo_score = max(40, min(100, ergo_score))
    ergo_rationale = (
        f"Grilla de {columns} col / {gutter}px gutter evaluada para plataforma '{ctx['plataforma']}' ({ctx['theme_mode']} mode)."
    )

    axes = [
        {
            "id": "vertical_rhythm",
            "label": "Ritmo Vertical",
            "score": rhythm_score,
            "status": _axis_status(rhythm_score),
            "rationale": rhythm_rationale,
        },
        {
            "id": "functional_density",
            "label": "Densidad Funcional",
            "score": density_score,
            "status": _axis_status(density_score),
            "rationale": density_rationale,
        },
        {
            "id": "morphological_harmony",
            "label": "Armonía Morfológica",
            "score": morph_score,
            "status": _axis_status(morph_score),
            "rationale": morph_rationale,
        },
        {
            "id": "platform_ergonomics",
            "label": "Ergonomía de Grilla",
            "score": ergo_score,
            "status": _axis_status(ergo_score),
            "rationale": ergo_rationale,
        },
    ]

    overall_score = round(sum(a["score"] for a in axes) / len(axes))
    return overall_score, axes


def generate_layout_recommendation(
    db: Session,
    proyecto_id: int,
    escala_espaciado_base: Optional[int] = None,
    radio_borde_base: Optional[int] = None,
    grid_columnas: Optional[int] = None,
    grid_gutter: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    proyecto = db.query(Proyecto).filter(Proyecto.id == proyecto_id).first()
    if not proyecto:
        return None

    ctx = _build_context(db, proyecto)
    recommended = _compute_recommended_values(ctx)

    current = dict(ctx["current_config"])
    if escala_espaciado_base is not None:
        current["escala_espaciado_base"] = escala_espaciado_base
    if radio_borde_base is not None:
        current["radio_borde_base"] = radio_borde_base
    if grid_columnas is not None:
        current["grid_columnas"] = grid_columnas
    if grid_gutter is not None:
        current["grid_gutter"] = grid_gutter

    overall_score, axes = _evaluate_candidate(current, recommended, ctx)

    return {
        "recommended": recommended,
        "overall_score": overall_score,
        "axes": axes,
        "context": {
            "plataforma": ctx["plataforma"],
            "arquetipo": ctx["arquetipo"],
            "arquetipo_label": ctx["arquetipo_label"],
            "baseline_grid_step": ctx["baseline_grid_step"],
            "escala_base": ctx["escala_base"],
            "fuente_principal": ctx["fuente_principal"],
            "font_category": ctx["font_category"],
            "estilo_iconos": ctx["estilo_iconos"],
            "theme_mode": ctx["theme_mode"],
            "wireframe_metrics": ctx["wireframe_metrics"],
        },
    }

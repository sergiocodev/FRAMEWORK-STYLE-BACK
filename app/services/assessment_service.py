import copy
import secrets
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from app.models.assessment_model import EvaluacionEstetica, EvaluacionHallazgo, EvaluacionVisawiEncuesta
from app.schemas.assessment_schema import (
    EvaluacionUpdate,
    HallazgoCreate,
    HallazgoUpdate,
    ChecklistItemUpdate,
    VisawiEncuestaRespuestaInput
)
from typing import Optional, List, Dict, Any

DEFAULT_SUBCRITERIOS_MAP = {
    "c1": [
        {"id": "c1_s1", "titulo": "Distancia menor entre etiquetas y sus controles asociados que respecto a otros campos.", "cumple": False},
        {"id": "c1_s2", "titulo": "Agrupación visual clara de controles relacionados y sus textos de ayuda o validación.", "cumple": False},
        {"id": "c1_s3", "titulo": "Separación nítida (espacio en blanco suficiente) entre bloques temáticos distintos.", "cumple": False}
    ],
    "c2": [
        {"id": "c2_s1", "titulo": "Botones con misma jerarquía comparten color, radio de esquina y tamaño.", "cumple": False},
        {"id": "c2_s2", "titulo": "Tipografías consistentes para títulos y subtítulos del mismo nivel.", "cumple": False},
        {"id": "c2_s3", "titulo": "Iconografía con estilo gráfico unificado (sin mezclar lineal y relleno).", "cumple": False}
    ],
    "c3": [
        {"id": "c3_s1", "titulo": "Flujo de lectura visual alineado a patrones naturales (Z o F).", "cumple": False},
        {"id": "c3_s2", "titulo": "Secuencia ordenada y progresiva en formularios o embudos de acción.", "cumple": False},
        {"id": "c3_s3", "titulo": "Guías visuales o flechas claras para scroll, paginación y carruseles.", "cumple": False}
    ],
    "c4": [
        {"id": "c4_s1", "titulo": "Iconos, ilustraciones y logotipos con trazos abiertos o formas implícitas se reconocen de inmediato.", "cumple": False},
        {"id": "c4_s2", "titulo": "Contenedores, listas y tarjetas se perciben como unidades completas sin abusar de bordes o recuadros innecesarios.", "cumple": False},
        {"id": "c4_s3", "titulo": "Elementos parcialmente visibles (carruseles, listas desplazables o indicadores de progreso) sugieren claramente la continuación del contenido.", "cumple": False}
    ],
    "c5": [
        {"id": "c5_s1", "titulo": "Contraste de color suficiente y legibilidad clara entre textos y fondos.", "cumple": False},
        {"id": "c5_s2", "titulo": "Elevación visual nítida en elementos flotantes (menús, tooltips, modales).", "cumple": False},
        {"id": "c5_s3", "titulo": "Fondo neutro que no compite con la información ni con los botones CTA.", "cumple": False}
    ]
}

DEFAULT_CHECKLIST = [
    {
        "id": "c1",
        "titulo": "Proximidad",
        "descripcion": "Los elementos relacionados se agrupan visualmente y se separan de los no vinculados.",
        "cumple": False,
        "estado": "pendiente",
        "observacion": "",
        "evaluado_por_ia": False,
        "pantalla_id": None,
        "pantalla_nombre": None,
        "subcriterios": [dict(x) for x in DEFAULT_SUBCRITERIOS_MAP["c1"]]
    },
    {
        "id": "c2",
        "titulo": "Similitud",
        "descripcion": "Los elementos similares en función comparten estilo visual, color y forma.",
        "cumple": False,
        "estado": "pendiente",
        "observacion": "",
        "evaluado_por_ia": False,
        "pantalla_id": None,
        "pantalla_nombre": None,
        "subcriterios": [dict(x) for x in DEFAULT_SUBCRITERIOS_MAP["c2"]]
    },
    {
        "id": "c3",
        "titulo": "Continuidad",
        "descripcion": "El ojo sigue un flujo visual natural y secuencial sin interrupciones.",
        "cumple": False,
        "estado": "pendiente",
        "observacion": "",
        "evaluado_por_ia": False,
        "pantalla_id": None,
        "pantalla_nombre": None,
        "subcriterios": [dict(x) for x in DEFAULT_SUBCRITERIOS_MAP["c3"]]
    },
    {
        "id": "c4",
        "titulo": "Cierre",
        "descripcion": "La mente completa formas implícitas o abiertas percibiendo los componentes como unidades coherentes sin sobrecargar con bordes.",
        "cumple": False,
        "estado": "pendiente",
        "observacion": "",
        "evaluado_por_ia": False,
        "pantalla_id": None,
        "pantalla_nombre": None,
        "subcriterios": [dict(x) for x in DEFAULT_SUBCRITERIOS_MAP["c4"]]
    },
    {
        "id": "c5",
        "titulo": "Figura - Fondo",
        "descripcion": "Se distingue claramente el contenido interactivo del fondo.",
        "cumple": False,
        "estado": "pendiente",
        "observacion": "",
        "evaluado_por_ia": False,
        "pantalla_id": None,
        "pantalla_nombre": None,
        "subcriterios": [dict(x) for x in DEFAULT_SUBCRITERIOS_MAP["c5"]]
    }
]

DEFAULT_REACTIVOS_MAP = {
    "Simplicidad": "Evaluación de la facilidad de uso y la ausencia de elementos innecesarios que puedan distraer al usuario.",
    "Diversidad": "Evaluación de la variedad y dinamismo en el diseño que mantienen el interés del usuario.",
    "Colorido": "Evaluación del atractivo, combinación y ejecución cromática de la interfaz.",
    "Artesanía": "Evaluación del cuidado, profesionalismo, actualidad y solidez conceptual del diseño."
}

DEFAULT_VISAWI = [
    {
        "dimension": "Simplicidad",
        "puntaje": 0.0,
        "target": 4.5,
        "reactivo": DEFAULT_REACTIVOS_MAP["Simplicidad"]
    },
    {
        "dimension": "Diversidad",
        "puntaje": 0.0,
        "target": 4.5,
        "reactivo": DEFAULT_REACTIVOS_MAP["Diversidad"]
    },
    {
        "dimension": "Colorido",
        "puntaje": 0.0,
        "target": 4.5,
        "reactivo": DEFAULT_REACTIVOS_MAP["Colorido"]
    },
    {
        "dimension": "Artesanía",
        "puntaje": 0.0,
        "target": 4.5,
        "reactivo": DEFAULT_REACTIVOS_MAP["Artesanía"]
    }
]

# 18 Reactivos psicométricos oficiales de Moshagen & Thielsch extraídos de VISAWIdev.xlsx
DEFAULT_VISAWI_ITEMS = [
    {"id": 1, "dimension": "Simplicidad", "pregunta": "La disposición parece demasiado densa.", "inverso": True},
    {"id": 2, "dimension": "Simplicidad", "pregunta": "La disposición parece bien estructurada.", "inverso": False},
    {"id": 3, "dimension": "Simplicidad", "pregunta": "La disposición es fácil de entender.", "inverso": False},
    {"id": 4, "dimension": "Artesanía", "pregunta": "El diseño del sitio carece de un concepto.", "inverso": True},
    {"id": 5, "dimension": "Artesanía", "pregunta": "La disposición parece diseñada de forma profesional.", "inverso": False},
    {"id": 6, "dimension": "Artesanía", "pregunta": "La disposición no está actualizada.", "inverso": True},
    {"id": 7, "dimension": "Diversidad", "pregunta": "El diseño resulta poco interesante.", "inverso": True},
    {"id": 8, "dimension": "Diversidad", "pregunta": "La disposición es ingeniosa.", "inverso": False},
    {"id": 9, "dimension": "Diversidad", "pregunta": "El diseño parece carecer de inspiración.", "inverso": True},
    {"id": 10, "dimension": "Diversidad", "pregunta": "La disposición resulta dinámica.", "inverso": False},
    {"id": 11, "dimension": "Diversidad", "pregunta": "La disposición presenta una variedad agradable.", "inverso": False},
    {"id": 12, "dimension": "Simplicidad", "pregunta": "El sitio parece desigual.", "inverso": True},
    {"id": 13, "dimension": "Simplicidad", "pregunta": "En este sitio, todos los elementos encajan bien entre sí.", "inverso": False},
    {"id": 14, "dimension": "Artesanía", "pregunta": "El sitio está diseñado con esmero.", "inverso": False},
    {"id": 15, "dimension": "Colorido", "pregunta": "La composición cromática es atractiva.", "inverso": False},
    {"id": 16, "dimension": "Colorido", "pregunta": "Los colores no combinan.", "inverso": True},
    {"id": 17, "dimension": "Colorido", "pregunta": "La elección de los colores está mal ejecutada.", "inverso": True},
    {"id": 18, "dimension": "Colorido", "pregunta": "Los colores resultan atractivos.", "inverso": False}
]

DEFAULT_JUSTIFICACIONES = [
    "Evaluación pendiente: completa la Revisión Heurística Gestalt, las encuestas VisAWI o las evaluaciones computacionales (TDA / Calista)."
]

DEFAULT_HALLAZGOS = []

_LEGACY_FAKE_HALLAZGOS = {
    "El botón principal no destaca suficientemente.",
    "La jerarquía de títulos genera confusión en la lectura.",
    "Espaciado entre secciones inconsistente.",
    "Iconos con estilo mixto (lineal y relleno).",
    "Texto secundario con bajo contraste.",
}

def calcular_metricas_globales(evaluacion: EvaluacionEstetica) -> dict:
    """
    Calcula el Score Global de Madurez Estética (0 - 100) y Nivel de Madurez:
    - 35% Cumplimiento Gradual de Principios Gestalt (Cumple: 100%, Parcial: 50%, No Cumple: 0%)
    - 35% Percepción de Usuarios VisAWI (escalado a 100)
    - 30% Tasa de Resolución de Hallazgos
    """
    # 1. Gestalt (0 - 100)
    checklist = evaluacion.checklist or []
    items_validos = [item for item in checklist if isinstance(item, dict) and item.get("estado") != "no_aplica"]
    total_gestalt = len(items_validos)
    cumplidos_gestalt = 0
    parciales_gestalt = 0
    no_cumple_gestalt = 0
    puntos_gestalt = 0.0

    if total_gestalt > 0:
        for item in items_validos:
            estado = item.get("estado")
            if estado == "cumple":
                cumplidos_gestalt += 1
                puntos_gestalt += 1.0
            elif estado == "parcial":
                parciales_gestalt += 1
                puntos_gestalt += 0.5
            elif estado == "no_cumple":
                no_cumple_gestalt += 1
                puntos_gestalt += 0.0
            elif estado == "pendiente":
                puntos_gestalt += 0.0
            else:
                if item.get("cumple") is True:
                    cumplidos_gestalt += 1
                    puntos_gestalt += 1.0
                else:
                    no_cumple_gestalt += 1
                    puntos_gestalt += 0.0
        gestalt_pct = (puntos_gestalt / total_gestalt) * 100.0
    else:
        gestalt_pct = 0.0

    # 2. VisAWI (0 - 100) en escala Likert 1 a 7 (Moshagen & Thielsch)
    visawi = evaluacion.visawi_metricas or []
    if visawi:
        promedio_visawi = sum(float(m.get("puntaje", 0)) for m in visawi if isinstance(m, dict)) / len(visawi)
    else:
        promedio_visawi = 0.0
    visawi_pct = min(100.0, max(0.0, (promedio_visawi / 7.0) * 100))

    # 3. Hallazgos (0 - 100)
    hallazgos = evaluacion.hallazgos or []
    total_h = len(hallazgos)
    resueltos_h = sum(1 for h in hallazgos if h.resuelto)
    criticos_pendientes = sum(1 for h in hallazgos if h.severidad == "critico" and not h.resuelto)

    if total_h > 0:
        hallazgos_pct = (resueltos_h / total_h) * 100
    else:
        hallazgos_pct = 100.0

    # Ponderación
    score_raw = (gestalt_pct * 0.35) + (visawi_pct * 0.35) + (hallazgos_pct * 0.30)
    
    # Penalización fuerte si hay críticos sin resolver
    if criticos_pendientes > 0:
        score_final = min(score_raw, 68.0) # No puede pasar de 68 si tiene críticos
    else:
        score_final = score_raw

    score_final = round(score_final, 1)

    # Nivel de Madurez
    if score_final >= 88 and criticos_pendientes == 0:
        nivel = "Nivel Platino (Certificación Estética STYLE)"
    elif score_final >= 75 and criticos_pendientes == 0:
        nivel = "Nivel Oro (Aprobado con Observaciones)"
    elif score_final >= 60:
        nivel = "Nivel Plata (Requiere Ajustes Visuales)"
    else:
        nivel = "Nivel Bronce (Bloqueado / No Aprobado)"

    return {
        "score_estetico": score_final,
        "nivel_madurez": nivel,
        "criticos_pendientes": criticos_pendientes,
        "promedio_visawi": round(promedio_visawi, 2),
        "gestalt_cumplidos": cumplidos_gestalt,
        "gestalt_parciales": parciales_gestalt,
        "gestalt_no_cumple": no_cumple_gestalt,
        "gestalt_score_pct": round(gestalt_pct, 1),
        "gestalt_total": total_gestalt
    }

def recalcular_justificaciones(evaluacion: EvaluacionEstetica) -> List[str]:
    justificaciones = []
    metricas = calcular_metricas_globales(evaluacion)
    
    # Gestalt
    if metricas["gestalt_total"] > 0:
        parciales = metricas.get("gestalt_parciales", 0)
        evaluados = metricas["gestalt_cumplidos"] + parciales + metricas.get("gestalt_no_cumple", 0)
        if evaluados == 0:
            justificaciones.append(
                f"Principios de Gestalt: 0 de {metricas['gestalt_total']} principios evaluados (pendiente de revisión)."
            )
        elif parciales > 0:
            justificaciones.append(
                f"Principios de Gestalt: {metricas['gestalt_cumplidos']} cumplidos y {parciales} con observaciones de {metricas['gestalt_total']} evaluados."
            )
        else:
            justificaciones.append(
                f"Principios de Gestalt: {metricas['gestalt_cumplidos']} de {metricas['gestalt_total']} principios verificados."
            )
    
    # VisAWI (Escala 1 a 7 oficial de VISAWIdev.xlsx)
    if metricas["promedio_visawi"] > 0:
        justificaciones.append(f"Índice de Percepción Estética VisAWI: {metricas['promedio_visawi']}/7.0.")
    else:
        justificaciones.append("Índice de Percepción Estética VisAWI: Sin encuestas registradas aún.")

    # Hallazgos críticos
    criticos = metricas["criticos_pendientes"]
    sin_evaluaciones = (
        metricas["promedio_visawi"] == 0
        and metricas["gestalt_cumplidos"] == 0
        and metricas.get("gestalt_parciales", 0) == 0
        and metricas.get("gestalt_no_cumple", 0) == 0
        and len(evaluacion.hallazgos or []) == 0
    )
    if criticos > 0:
        justificaciones.append(f"Alerta Crítica: Existen {criticos} hallazgo(s) crítico(s) pendientes de resolución.")
        evaluacion.conclusion_estado = "Requiere Ajustes"
        evaluacion.conclusion_texto = f"Se detectaron {criticos} hallazgo(s) crítico(s) pendientes de resolver antes de finalizar."
    elif sin_evaluaciones:
        justificaciones.append("Evaluación inicializada sin hallazgos registrados. Ejecuta los métodos de evaluación para generar evidencia.")
        evaluacion.conclusion_estado = "Pendiente"
        evaluacion.conclusion_texto = "Aún no se han registrado evaluaciones ni hallazgos en esta fase."
    else:
        justificaciones.append("Control de Calidad: No se identifican hallazgos críticos bloqueantes para el cierre.")
        evaluacion.conclusion_estado = "Listo para Cierre"
        evaluacion.conclusion_texto = "Las evaluaciones registradas no presentan hallazgos críticos pendientes."

    evaluacion.justificaciones = justificaciones
    flag_modified(evaluacion, "justificaciones")
    return justificaciones


def normalizar_checklist(checklist_raw) -> List[dict]:
    if not checklist_raw:
        return copy.deepcopy(DEFAULT_CHECKLIST)

    lista = []
    if isinstance(checklist_raw, list):
        lista = checklist_raw
    elif isinstance(checklist_raw, dict):
        lista = [
            {
                "id": str(k),
                "titulo": str(k).replace("_", " ").title(),
                "descripcion": "Verificación estética del principio.",
                "cumple": bool(v)
            }
            for k, v in checklist_raw.items()
        ]
    else:
        return copy.deepcopy(DEFAULT_CHECKLIST)

    resultado = []
    for raw_item in lista:
        if not isinstance(raw_item, dict):
            continue
        item = dict(raw_item)
        item_id = str(item.get("id", ""))

        # Asegurar estado gradual
        estado = item.get("estado")
        if not estado:
            estado = "cumple" if item.get("cumple") is True else "no_cumple"
        item["estado"] = estado
        item["cumple"] = (estado == "cumple")

        # Asegurar observacion
        if "observacion" not in item or item["observacion"] is None:
            item["observacion"] = ""

        # Asegurar evaluado_por_ia
        if "evaluado_por_ia" not in item:
            item["evaluado_por_ia"] = False

        # Asegurar subcriterios
        subs = item.get("subcriterios")
        if not subs or not isinstance(subs, list):
            default_subs = DEFAULT_SUBCRITERIOS_MAP.get(item_id, [])
            item["subcriterios"] = [dict(s) for s in default_subs]
        else:
            item["subcriterios"] = [dict(s) for s in subs if isinstance(s, dict)]

        resultado.append(item)

    return resultado if resultado else copy.deepcopy(DEFAULT_CHECKLIST)

def normalizar_visawi(visawi_raw) -> List[dict]:
    if not visawi_raw:
        return [dict(x) for x in DEFAULT_VISAWI]
    
    lista = []
    if isinstance(visawi_raw, list):
        lista = visawi_raw
    elif isinstance(visawi_raw, dict):
        for k, v in visawi_raw.items():
            if k == "media_global":
                continue
            try:
                puntaje = float(v)
            except (ValueError, TypeError):
                puntaje = 5.5
            dim = str(k).replace("_", " ").title()
            lista.append({
                "dimension": dim,
                "puntaje": puntaje
            })
    else:
        return [dict(x) for x in DEFAULT_VISAWI]

    # Mapeo de dimensiones a las 4 subescalas canónicas de VISAWIdev.xlsx
    DIMENSION_MAPPING = {
        "Simplicidad": "Simplicidad",
        "Claridad": "Artesanía",
        "Artesanía": "Artesanía",
        "Artesania": "Artesanía",
        "Artesanado": "Artesanía",
        "Diversidad": "Diversidad",
        "Armonía": "Colorido",
        "Armonia": "Colorido",
        "Colorido": "Colorido",
        "Simetría": "Artesanía",
        "Simetria": "Artesanía",
        "Jerarquía": "Artesanía",
        "Jerarquia": "Artesanía",
        "Consistencia": "Simplicidad",
        "Estética general": "Colorido",
        "Estetica General": "Colorido"
    }

    # Detectar si vienen en escala 1 a 5 para convertirlas proporcionalmente a 1 a 7
    scores_detectados = []
    for it in lista:
        if isinstance(it, dict) and "puntaje" in it:
            try:
                scores_detectados.append(float(it["puntaje"]))
            except (ValueError, TypeError):
                pass
    escala_5 = len(scores_detectados) > 0 and max(scores_detectados) <= 5.0 and len(lista) == 5

    dimensiones_procesadas = {}
    for item in lista:
        if not isinstance(item, dict):
            continue
        dim_raw = str(item.get("dimension", "")).strip()
        dim_norm = DIMENSION_MAPPING.get(dim_raw, dim_raw)
        try:
            puntaje = float(item.get("puntaje", 0.0))
        except (ValueError, TypeError):
            puntaje = 0.0
        try:
            target = float(item.get("target", 6.0))
        except (ValueError, TypeError):
            target = 6.0

        if escala_5 and puntaje > 0:
            # Conversión de escala 1-5 a escala 1-7
            puntaje = round(1.0 + (puntaje - 1.0) * (6.0 / 4.0), 1)
            target = round(1.0 + (target - 1.0) * (6.0 / 4.0), 1)

        reactivo = DEFAULT_REACTIVOS_MAP.get(dim_norm, item.get("reactivo") or "Evaluación psicométrica del principio.")
        puntaje_norm = 0.0 if puntaje <= 0 else round(min(7.0, max(1.0, puntaje)), 1)
        dimensiones_procesadas[dim_norm] = {
            "dimension": dim_norm,
            "puntaje": puntaje_norm,
            "target": round(min(7.0, max(1.0, target)), 1),
            "reactivo": reactivo
        }

    # Asegurar exactamente las 4 dimensiones canónicas
    res = []
    for default_m in DEFAULT_VISAWI:
        dim = default_m["dimension"]
        if dim in dimensiones_procesadas:
            res.append(dimensiones_procesadas[dim])
        else:
            res.append(dict(default_m))

    return res if res else [dict(x) for x in DEFAULT_VISAWI]

def normalizar_justificaciones(just_raw) -> List[str]:
    if not just_raw:
        return list(DEFAULT_JUSTIFICACIONES)
    if isinstance(just_raw, list):
        return [str(x) for x in just_raw]
    if isinstance(just_raw, dict):
        return [f"{str(k).replace('_', ' ').title()}: {v}" for k, v in just_raw.items()]
    return [str(just_raw)]

DIMENSION_ITEMS = {
    "Simplicidad": [1, 2, 3, 12, 13],
    "Diversidad": [7, 8, 9, 10, 11],
    "Colorido": [15, 16, 17, 18],
    "Artesanía": [4, 5, 6, 14]
}

def calcular_scores_visawi_desde_respuestas(respuestas: dict) -> dict:
    """
    Calcula los puntajes de las 4 subescalas y el score global a partir de las respuestas Likert (1..7).
    Aplica inversión psicométrica oficial: score = 8 - rating para ítems negativos.
    """
    scores_ajustados = {}

    for item in DEFAULT_VISAWI_ITEMS:
        i_id = item["id"]
        raw_val = respuestas.get(i_id, respuestas.get(str(i_id), 4))
        try:
            val = float(raw_val)
        except (ValueError, TypeError):
            val = 4.0
        val = max(1.0, min(7.0, val))

        if item.get("inverso"):
            scores_ajustados[i_id] = 8.0 - val
        else:
            scores_ajustados[i_id] = val

    # Subescalas
    dim_scores = {}
    for dim, item_ids in DIMENSION_ITEMS.items():
        vals = [scores_ajustados.get(i, 4.0) for i in item_ids]
        dim_scores[dim] = round(sum(vals) / len(vals), 2)

    score_global = round(sum(dim_scores.values()) / len(dim_scores), 2)

    return {
        "scores_ajustados": scores_ajustados,
        "Simplicidad": dim_scores["Simplicidad"],
        "Diversidad": dim_scores["Diversidad"],
        "Colorido": dim_scores["Colorido"],
        "Artesanía": dim_scores["Artesanía"],
        "score_global": score_global
    }

def actualizar_metricas_visawi_desde_bd(db: Session, evaluacion: EvaluacionEstetica, commit: bool = True):
    """
    Recalcula las métricas de VisAWI consolidadas en base a las encuestas reales guardadas en la base de datos.
    """
    todas_encuestas = db.query(EvaluacionVisawiEncuesta).filter(
        EvaluacionVisawiEncuesta.evaluacion_id == evaluacion.id
    ).all()

    if todas_encuestas:
        n = len(todas_encuestas)
        avg_simp = round(sum(e.score_simplicidad for e in todas_encuestas) / n, 1)
        avg_div = round(sum(e.score_diversidad for e in todas_encuestas) / n, 1)
        avg_col = round(sum(e.score_armonia for e in todas_encuestas) / n, 1)
        avg_art = round(sum(e.score_claridad for e in todas_encuestas) / n, 1)

        targets_actuales = {}
        if isinstance(evaluacion.visawi_metricas, list):
            for m in evaluacion.visawi_metricas:
                if isinstance(m, dict) and "dimension" in m:
                    targets_actuales[m["dimension"]] = m.get("target", 4.5)

        evaluacion.visawi_metricas = [
            {
                "dimension": "Simplicidad",
                "puntaje": avg_simp,
                "target": targets_actuales.get("Simplicidad", 4.5),
                "reactivo": DEFAULT_REACTIVOS_MAP["Simplicidad"]
            },
            {
                "dimension": "Diversidad",
                "puntaje": avg_div,
                "target": targets_actuales.get("Diversidad", 4.5),
                "reactivo": DEFAULT_REACTIVOS_MAP["Diversidad"]
            },
            {
                "dimension": "Colorido",
                "puntaje": avg_col,
                "target": targets_actuales.get("Colorido", 4.5),
                "reactivo": DEFAULT_REACTIVOS_MAP["Colorido"]
            },
            {
                "dimension": "Artesanía",
                "puntaje": avg_art,
                "target": targets_actuales.get("Artesanía", 4.5),
                "reactivo": DEFAULT_REACTIVOS_MAP["Artesanía"]
            }
        ]
        flag_modified(evaluacion, "visawi_metricas")
        evaluacion.respuestas_completadas = n
        if evaluacion.total_respuestas < n:
            evaluacion.total_respuestas = n
    else:
        evaluacion.visawi_metricas = normalizar_visawi(evaluacion.visawi_metricas)
        flag_modified(evaluacion, "visawi_metricas")

    recalcular_justificaciones(evaluacion)
    if commit:
        db.commit()
        db.refresh(evaluacion)

def get_local_ip() -> str:
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip = '127.0.0.1'
    finally:
        s.close()
    return ip


def _generate_visawi_token() -> str:
    """Genera un token criptográficamente seguro e impredecible para encuestas VisAWI."""
    return f"vis-{secrets.token_urlsafe(16)}"


def get_or_create_evaluacion(db: Session, proyecto_id: int) -> EvaluacionEstetica:
    evaluacion = db.query(EvaluacionEstetica).filter(EvaluacionEstetica.proyecto_id == proyecto_id).first()
    if not evaluacion:
        evaluacion = EvaluacionEstetica(
            proyecto_id=proyecto_id,
            metodo_seleccionado="Revisión Heurística (Checklist)",
            estado="en_proceso",
            encuesta_url=f"https://style-eval.com/survey/proj-{proyecto_id}",
            encuesta_token=_generate_visawi_token(),
            total_respuestas=30,
            respuestas_completadas=0,
            conclusion_estado="Pendiente",
            conclusion_texto="Aún no se han registrado evaluaciones ni hallazgos en esta fase.",
            checklist=copy.deepcopy(DEFAULT_CHECKLIST),
            visawi_metricas=[dict(x) for x in DEFAULT_VISAWI],
            justificaciones=list(DEFAULT_JUSTIFICACIONES)
        )
        db.add(evaluacion)
        db.commit()
        db.refresh(evaluacion)

        recalcular_justificaciones(evaluacion)
        db.commit()
        db.refresh(evaluacion)
    else:
        # Asegurar que formatos antiguos o incompletos se normalicen automáticamente
        changed = False
        if not evaluacion.encuesta_token:
            evaluacion.encuesta_token = _generate_visawi_token()
            changed = True
        needs_norm = False
        if isinstance(evaluacion.checklist, dict) or not evaluacion.checklist:
            needs_norm = True
        elif isinstance(evaluacion.checklist, list):
            for it in evaluacion.checklist:
                if isinstance(it, dict) and ("subcriterios" not in it or "estado" not in it):
                    needs_norm = True
                    break
        if needs_norm:
            evaluacion.checklist = normalizar_checklist(evaluacion.checklist)
            flag_modified(evaluacion, "checklist")
            changed = True

        # Si existen encuestas reales en la base de datos, sincronizar los promedios reales
        encuestas_reales = db.query(EvaluacionVisawiEncuesta).filter(
            EvaluacionVisawiEncuesta.evaluacion_id == evaluacion.id
        ).all()
        if encuestas_reales:
            actualizar_metricas_visawi_desde_bd(db, evaluacion, commit=False)
            changed = True
        else:
            needs_visawi_norm = False
            if isinstance(evaluacion.visawi_metricas, dict) or not evaluacion.visawi_metricas:
                needs_visawi_norm = True
            elif isinstance(evaluacion.visawi_metricas, list):
                dims_presentes = [m.get("dimension") for m in evaluacion.visawi_metricas if isinstance(m, dict)]
                if len(evaluacion.visawi_metricas) != 4 or set(dims_presentes) != {"Simplicidad", "Diversidad", "Colorido", "Artesanía"}:
                    needs_visawi_norm = True
                else:
                    for m in evaluacion.visawi_metricas:
                        if isinstance(m, dict) and ("target" not in m or "reactivo" not in m):
                            needs_visawi_norm = True
                            break
            if needs_visawi_norm:
                evaluacion.visawi_metricas = normalizar_visawi(evaluacion.visawi_metricas)
                flag_modified(evaluacion, "visawi_metricas")
                changed = True
            elif isinstance(evaluacion.visawi_metricas, list):
                puntajes_actuales = [round(float(m.get("puntaje", 0)), 1) for m in evaluacion.visawi_metricas if isinstance(m, dict)]
                if puntajes_actuales == [5.8, 6.1, 5.2, 5.9]:
                    evaluacion.visawi_metricas = [dict(x) for x in DEFAULT_VISAWI]
                    flag_modified(evaluacion, "visawi_metricas")
                    changed = True

        # Limpiar checklist pre-llenado ficticio si coincide exactamente con la plantilla antigua sin editar
        if isinstance(evaluacion.checklist, list) and len(evaluacion.checklist) == 5:
            obs_map = {str(it.get("id")): it.get("observacion", "") for it in evaluacion.checklist if isinstance(it, dict)}
            if (
                obs_map.get("c1") == "Buen agrupamiento de controles y etiquetas en tarjetas principales."
                and obs_map.get("c4") == "Modales y secciones secundarias carecen de delimitación de fondo clara."
            ):
                evaluacion.checklist = [dict(x) for x in DEFAULT_CHECKLIST]
                flag_modified(evaluacion, "checklist")
                changed = True

        # Limpiar hallazgos ficticios antiguos si ninguno fue resuelto ni editado manualmente
        if evaluacion.hallazgos:
            problemas_actuales = {h.problema for h in evaluacion.hallazgos}
            todos_sin_resolver = all(not h.resuelto for h in evaluacion.hallazgos)
            if todos_sin_resolver and problemas_actuales.issubset(_LEGACY_FAKE_HALLAZGOS):
                for h_fake in list(evaluacion.hallazgos):
                    db.delete(h_fake)
                db.flush()
                changed = True

        if isinstance(evaluacion.justificaciones, dict):
            evaluacion.justificaciones = normalizar_justificaciones(evaluacion.justificaciones)
            flag_modified(evaluacion, "justificaciones")
            changed = True
        
        if changed:
            recalcular_justificaciones(evaluacion)
            db.commit()
            db.refresh(evaluacion)

    # Calcular score global, nivel de madurez y adjuntar pantallas de Fase 4
    metricas = calcular_metricas_globales(evaluacion)
    evaluacion.score_estetico = metricas["score_estetico"]
    evaluacion.nivel_madurez = metricas["nivel_madurez"]
    evaluacion.pantallas_fase4 = get_pantallas_fase4_summary(db, proyecto_id)
    evaluacion.server_network_ip = get_local_ip()

    total_m = getattr(evaluacion, "total_respuestas", 12) or 12
    comp_m = getattr(evaluacion, "respuestas_completadas", 0) or 0
    auto_c = getattr(evaluacion, "auto_cerrar_cupo", True)
    evaluacion.cupo_alcanzado = bool(auto_c and comp_m >= total_m and total_m > 0)

    return evaluacion

def registrar_respuesta_visawi(db: Session, proyecto_id: int, payload: VisawiEncuestaRespuestaInput) -> EvaluacionEstetica:
    """
    Guarda en la base de datos MySQL una respuesta real al cuestionario oficial VisAWI (18 reactivos).
    Recalcula las subescalas psicométricas considerando los ítems inversos y actualiza la evaluación global.
    """
    evaluacion = get_or_create_evaluacion(db, proyecto_id)

    if payload.reiniciar_muestra:
        db.query(EvaluacionVisawiEncuesta).filter(
            EvaluacionVisawiEncuesta.evaluacion_id == evaluacion.id
        ).delete()
        db.commit()

    calculo = calcular_scores_visawi_desde_respuestas(payload.respuestas)
    respuestas_clean = {str(k): int(v) for k, v in payload.respuestas.items()}

    nueva_encuesta = EvaluacionVisawiEncuesta(
        evaluacion_id=evaluacion.id,
        evaluador_nombre=payload.evaluador_nombre or "Participante Anónimo",
        evaluador_rol=payload.evaluador_rol or "Participante Anónimo",
        respuestas=respuestas_clean,
        score_simplicidad=calculo["Simplicidad"],
        score_claridad=calculo["Artesanía"],
        score_diversidad=calculo["Diversidad"],
        score_armonia=calculo["Colorido"],
        score_global=calculo["score_global"]
    )
    db.add(nueva_encuesta)
    db.commit()
    db.refresh(nueva_encuesta)

    # Actualizar promedios y justificaciones en la evaluación principal
    actualizar_metricas_visawi_desde_bd(db, evaluacion, commit=True)
    return get_or_create_evaluacion(db, proyecto_id)

def eliminar_respuesta_visawi(db: Session, proyecto_id: int, encuesta_id: int) -> EvaluacionEstetica:
    """
    Elimina una encuesta de VisAWI registrada y recalcula los promedios globales.
    """
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    encuesta = db.query(EvaluacionVisawiEncuesta).filter(
        EvaluacionVisawiEncuesta.id == encuesta_id,
        EvaluacionVisawiEncuesta.evaluacion_id == evaluacion.id
    ).first()
    if encuesta:
        db.delete(encuesta)
        db.commit()

    actualizar_metricas_visawi_desde_bd(db, evaluacion, commit=True)
    return get_or_create_evaluacion(db, proyecto_id)

def listar_encuestas_visawi(db: Session, proyecto_id: int) -> List[EvaluacionVisawiEncuesta]:
    """
    Retorna la lista de todas las encuestas VisAWI registradas en la base de datos para este proyecto.
    """
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    return db.query(EvaluacionVisawiEncuesta).filter(
        EvaluacionVisawiEncuesta.evaluacion_id == evaluacion.id
    ).order_by(EvaluacionVisawiEncuesta.id.desc()).all()


def update_evaluacion(db: Session, proyecto_id: int, eval_in: EvaluacionUpdate) -> EvaluacionEstetica:
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    update_data = eval_in.model_dump(exclude_unset=True) if hasattr(eval_in, 'model_dump') else eval_in.dict(exclude_unset=True)

    for field, value in update_data.items():
        setattr(evaluacion, field, value)
        if field in ["checklist", "visawi_metricas", "justificaciones"]:
            flag_modified(evaluacion, field)

    # Actualizar justificaciones si no se enviaron explícitas
    if "justificaciones" not in update_data:
        recalcular_justificaciones(evaluacion)

    db.commit()
    return get_or_create_evaluacion(db, proyecto_id)

def update_checklist_item(db: Session, proyecto_id: int, item_id: str, item_in: ChecklistItemUpdate) -> EvaluacionEstetica:
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    checklist = [dict(i) for i in (evaluacion.checklist or [])]

    updated = False
    for item in checklist:
        if item.get("id") == item_id:
            # Subcriterio toggle o set
            if item_in.subcriterio_id is not None:
                subs = [dict(s) for s in item.get("subcriterios", [])]
                for s in subs:
                    if s.get("id") == item_in.subcriterio_id:
                        if item_in.subcriterio_cumple is not None:
                            s["cumple"] = item_in.subcriterio_cumple
                        else:
                            s["cumple"] = not s.get("cumple", False)
                        break
                item["subcriterios"] = subs
                
                # Auto-calcular estado gradual si no se fijó explícitamente
                if item_in.estado is None:
                    total_s = len(subs)
                    cumplidos_s = sum(1 for s in subs if s.get("cumple") is True)
                    if cumplidos_s == total_s and total_s > 0:
                        item["estado"] = "cumple"
                        item["cumple"] = True
                    elif cumplidos_s > 0:
                        item["estado"] = "parcial"
                        item["cumple"] = False
                    else:
                        item["estado"] = "no_cumple"
                        item["cumple"] = False

            if item_in.subcriterios is not None:
                item["subcriterios"] = [s.model_dump() if hasattr(s, 'model_dump') else dict(s) for s in item_in.subcriterios]

            if item_in.estado is not None:
                item["estado"] = item_in.estado
                item["cumple"] = (item_in.estado == "cumple")
                # Sincronizar subcriterios cuando se cambia el estado global directamente
                if item_in.subcriterio_id is None and item_in.subcriterios is None:
                    subs = [dict(s) for s in item.get("subcriterios", [])]
                    if item_in.estado == "cumple":
                        for s in subs:
                            s["cumple"] = True
                        item["subcriterios"] = subs
                    elif item_in.estado in ("no_cumple", "no_aplica", "pendiente"):
                        for s in subs:
                            s["cumple"] = False
                        item["subcriterios"] = subs

            if item_in.cumple is not None and item_in.estado is None:
                item["cumple"] = item_in.cumple
                item["estado"] = "cumple" if item_in.cumple else "no_cumple"

            if item_in.observacion is not None:
                item["observacion"] = item_in.observacion

            if item_in.evaluado_por_ia is not None:
                item["evaluado_por_ia"] = item_in.evaluado_por_ia

            updated = True
            break

    if updated:
        evaluacion.checklist = checklist
        flag_modified(evaluacion, "checklist")
        recalcular_justificaciones(evaluacion)
        metricas = calcular_metricas_globales(evaluacion)
        evaluacion.score_estetico = metricas["score_estetico"]
        evaluacion.nivel_madurez = metricas["nivel_madurez"]
        db.commit()
        db.refresh(evaluacion)

    return evaluacion

def toggle_checklist_item(db: Session, proyecto_id: int, item_id: str, cumple: Optional[bool] = None) -> EvaluacionEstetica:
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    checklist = [dict(i) for i in (evaluacion.checklist or [])]
    
    updated = False
    for item in checklist:
        if item.get("id") == item_id:
            if cumple is not None:
                item["cumple"] = cumple
            else:
                item["cumple"] = not item.get("cumple", False)
            item["estado"] = "cumple" if item["cumple"] else "no_cumple"
            updated = True
            break
            
    if updated:
        evaluacion.checklist = checklist
        flag_modified(evaluacion, "checklist")
        recalcular_justificaciones(evaluacion)
        metricas = calcular_metricas_globales(evaluacion)
        evaluacion.score_estetico = metricas["score_estetico"]
        evaluacion.nivel_madurez = metricas["nivel_madurez"]
        db.commit()
        db.refresh(evaluacion)

    return evaluacion

def add_hallazgo(db: Session, proyecto_id: int, hallazgo_in: HallazgoCreate) -> EvaluacionHallazgo:
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    data = hallazgo_in.model_dump() if hasattr(hallazgo_in, 'model_dump') else hallazgo_in.dict()
    hallazgo = EvaluacionHallazgo(
        evaluacion_id=evaluacion.id,
        **data
    )
    db.add(hallazgo)
    db.commit()
    db.refresh(hallazgo)
    
    # Recalcular justificaciones de la evaluación
    recalcular_justificaciones(evaluacion)
    db.commit()
    
    return hallazgo

def update_hallazgo(db: Session, hallazgo_id: int, hallazgo_in: HallazgoUpdate) -> Optional[EvaluacionHallazgo]:
    hallazgo = db.query(EvaluacionHallazgo).filter(EvaluacionHallazgo.id == hallazgo_id).first()
    if not hallazgo:
        return None

    update_data = hallazgo_in.model_dump(exclude_unset=True) if hasattr(hallazgo_in, 'model_dump') else hallazgo_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(hallazgo, field, value)

    db.commit()
    db.refresh(hallazgo)
    
    # Recalcular justificaciones
    evaluacion = hallazgo.evaluacion
    if evaluacion:
        recalcular_justificaciones(evaluacion)
        db.commit()

    return hallazgo

def toggle_hallazgo_resuelto(db: Session, hallazgo_id: int) -> Optional[EvaluacionHallazgo]:
    hallazgo = db.query(EvaluacionHallazgo).filter(EvaluacionHallazgo.id == hallazgo_id).first()
    if not hallazgo:
        return None

    hallazgo.resuelto = not bool(hallazgo.resuelto)
    db.commit()
    db.refresh(hallazgo)
    
    evaluacion = hallazgo.evaluacion
    if evaluacion:
        recalcular_justificaciones(evaluacion)
        db.commit()

    return hallazgo

def delete_hallazgo(db: Session, hallazgo_id: int) -> bool:
    hallazgo = db.query(EvaluacionHallazgo).filter(EvaluacionHallazgo.id == hallazgo_id).first()
    if not hallazgo:
        return False

    evaluacion = hallazgo.evaluacion
    db.delete(hallazgo)
    db.commit()

    if evaluacion:
        recalcular_justificaciones(evaluacion)
        db.commit()

    return True

def get_pantallas_fase4_summary(db: Session, proyecto_id: int) -> List[dict]:
    """
    Obtiene las pantallas diseñadas en Fase 4 para este proyecto con sus archivos y alertas.
    """
    import os
    from app.models.diseno_conceptual_model import NodoPantalla
    from app.models.diseno_detallado_model import DisenoDetalladoArchivo
    # Buscar todos los diseños detallados existentes para este proyecto
    disenos_proyecto = db.query(DisenoDetalladoArchivo).join(
        NodoPantalla, DisenoDetalladoArchivo.nodo_id == NodoPantalla.id
    ).filter(
        NodoPantalla.proyecto_id == proyecto_id
    ).all()
    
    # También incluir cualquier nodo de fase 4 que esté pendiente de diseño
    nodos_fase4 = db.query(NodoPantalla).filter(
        NodoPantalla.proyecto_id == proyecto_id,
        NodoPantalla.fase_creacion == 4
    ).all()
    
    nodos_vistos = set()
    resultado = []

    for diseno in disenos_proyecto:
        n = diseno.nodo
        if not n:
            continue
        nodos_vistos.add(n.id)
        
        archivo_url = None
        estado_diseno = diseno.estado.value if hasattr(diseno.estado, 'value') else str(diseno.estado)
        total_alertas = len(diseno.alertas)
        alertas_list = [
            {
                "id": a.id,
                "tipo": a.tipo.value if hasattr(a.tipo, 'value') else str(a.tipo),
                "elemento": a.elemento,
                "mensaje": a.mensaje,
                "detectado": a.detectado,
                "esperado": a.esperado
            }
            for a in diseno.alertas
        ]
        
        if diseno.archivo:
            archivo_url = f"/uploads/diseno_detallado/{os.path.basename(diseno.archivo.ruta_almacenamiento)}"

        resultado.append({
            "id": diseno.id,
            "nodo_id": n.id,
            "nombre_pantalla": n.nombre,
            "archivo_id": diseno.archivo_id,
            "archivo_url": archivo_url,
            "estado_diseno": estado_diseno,
            "total_alertas": total_alertas,
            "alertas": alertas_list
        })

    for n in nodos_fase4:
        if n.id not in nodos_vistos:
            nodos_vistos.add(n.id)
            resultado.append({
                "id": n.id,
                "nodo_id": n.id,
                "nombre_pantalla": n.nombre,
                "archivo_id": None,
                "archivo_url": None,
                "estado_diseno": "sin_diseno",
                "total_alertas": 0,
                "alertas": []
            })

        
    return resultado

def sync_fase4_alertas_to_hallazgos(db: Session, proyecto_id: int) -> dict:
    """
    Importa automáticamente las alertas reales de Fase 4 como hallazgos en la matriz de Fase 5 si aún no existen.
    """
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    pantallas = get_pantallas_fase4_summary(db, proyecto_id)
    
    importados = 0
    hallazgos_existentes = {h.problema.strip().lower() for h in evaluacion.hallazgos}
    
    for p in pantallas:
        for al in p.get("alertas", []):
            tipo = al.get("tipo", "info")
            if tipo == "info":
                continue  # Solo alertas de atención o error
            
            severidad = "critico" if tipo == "error" else "mayor"
            texto_problema = f"[{p['nombre_pantalla']}] {al['elemento']}: {al['mensaje']}"
            
            if texto_problema.strip().lower() not in hallazgos_existentes:
                nuevo_h = EvaluacionHallazgo(
                    evaluacion_id=evaluacion.id,
                    problema=texto_problema,
                    severidad=severidad,
                    fase_origen=4,
                    fase_origen_nombre="Diseño Detallado",
                    resuelto=False
                )
                db.add(nuevo_h)
                hallazgos_existentes.add(texto_problema.strip().lower())
                importados += 1
                
    if importados > 0:
        db.commit()
        db.refresh(evaluacion)
        recalcular_justificaciones(evaluacion)
        db.commit()
        db.refresh(evaluacion)
        
    return {"importados": importados, "total_hallazgos": len(evaluacion.hallazgos)}

async def auditar_estetica_con_ia(db: Session, proyecto_id: int) -> dict:
    """
    Utiliza Gemini AI Vision para inspeccionar los prototipos reales de Fase 4,
    evaluar principios Gestalt y estimar métricas psicométricas VisAWI.
    """
    import os
    from starlette.concurrency import run_in_threadpool
    from app.services.ai_client import generate_gemini_json, has_configured_api_keys
    from app.models.diseno_conceptual_model import NodoPantalla
    from app.models.diseno_detallado_model import DisenoDetalladoArchivo

    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    
    # Buscar pantallas con archivos en Fase 4
    disenos = db.query(DisenoDetalladoArchivo).join(NodoPantalla, DisenoDetalladoArchivo.nodo_id == NodoPantalla.id).filter(
        NodoPantalla.proyecto_id == proyecto_id
    ).all()
    
    # Obtener imágenes disponibles
    imagenes_paths = []
    for d in disenos:
        if d.archivo and os.path.exists(d.archivo.ruta_almacenamiento):
            imagenes_paths.append((d.nodo.nombre, d.archivo.ruta_almacenamiento))
            
    if has_configured_api_keys() and imagenes_paths:
        try:
            nombre_p, ruta_p = imagenes_paths[0]
            prompt = f"""Eres un evaluador y auditor experto en Estética de Interfaces UI/UX, Psicología de la Gestalt y psicometría de VisAWI.
Analiza la imagen o pantalla del prototipo de alta fidelidad adjunta (Pantalla: {nombre_p}).
Evalúa con rigor profesional y devuelve un JSON EXACTO con esta estructura:
{{
  "gestalt": [
    {{"id": "c1", "titulo": "Proximidad", "descripcion": "Los elementos relacionados se agrupan visualmente.", "cumple": true, "estado": "cumple", "observacion": "Texto breve técnico"}},
    {{"id": "c2", "titulo": "Similitud", "descripcion": "Los elementos similares se perciben como un grupo.", "cumple": true, "estado": "cumple", "observacion": "Texto breve técnico"}},
    {{"id": "c3", "titulo": "Continuidad", "descripcion": "El ojo sigue un flujo visual natural.", "cumple": true, "estado": "parcial", "observacion": "Texto breve técnico"}},
    {{"id": "c4", "titulo": "Cierre", "descripcion": "La información se percibe como una forma completa.", "cumple": true, "estado": "no_cumple", "observacion": "Texto breve técnico"}},
    {{"id": "c5", "titulo": "Figura - Fondo", "descripcion": "Se distingue claramente el contenido del fondo.", "cumple": true, "estado": "cumple", "observacion": "Texto breve técnico"}}
  ],
  "visawi": [
    {{"dimension": "Claridad", "puntaje": 4.5}},
    {{"dimension": "Simetría", "puntaje": 4.2}},
    {{"dimension": "Jerarquía", "puntaje": 4.4}},
    {{"dimension": "Consistencia", "puntaje": 4.6}},
    {{"dimension": "Estética general", "puntaje": 4.3}}
  ],
  "hallazgos_detectados": [
    {{"problema": "Descripción técnica del problema detectado", "severidad": "mayor|menor|critico"}}
  ],
  "dictamen_ia": "Breve párrafo con la conclusión ejecutiva de calidad estética."
}}
No devuelvas explicaciones fuera del bloque JSON."""

            data = await run_in_threadpool(
                generate_gemini_json,
                prompt,
                [ruta_p],
                0.2,
            )
            
            # Aplicar resultados a la evaluación
            if "gestalt" in data and isinstance(data["gestalt"], list):
                # Normalizar y marcar evaluado por IA
                norm_gestalt = normalizar_checklist(data["gestalt"])
                for it in norm_gestalt:
                    it["evaluado_por_ia"] = True
                evaluacion.checklist = norm_gestalt
                flag_modified(evaluacion, "checklist")
                
            if "visawi" in data and isinstance(data["visawi"], list):
                evaluacion.visawi_metricas = data["visawi"]
                flag_modified(evaluacion, "visawi_metricas")
                
            if "hallazgos_detectados" in data and isinstance(data["hallazgos_detectados"], list):
                for hd in data["hallazgos_detectados"]:
                    prob = f"[{imagenes_paths[0][0]}] {hd.get('problema', '')}"
                    sev = hd.get("severidad", "mayor")
                    # evitar duplicados
                    if not any(h.problema == prob for h in evaluacion.hallazgos):
                        nh = EvaluacionHallazgo(
                            evaluacion_id=evaluacion.id,
                            problema=prob,
                            severidad=sev,
                            fase_origen=4,
                            fase_origen_nombre="Auditoría IA Fase 4",
                            resuelto=False
                        )
                        db.add(nh)
                        
            db.commit()
            db.refresh(evaluacion)
            recalcular_justificaciones(evaluacion)
            db.commit()
            db.refresh(evaluacion)
            
            return {
                "success": True,
                "mensaje": "Auditoría estética con IA completada exitosamente a partir de los prototipos Hi-Fi de Fase 4.",
                "dictamen": data.get("dictamen_ia", "Evaluación estética completada.")
            }
        except Exception as e:
            import traceback
            traceback.print_exc()

    # Si no hay API key o no hay imágenes, o falla la red, sincronizamos heurística inteligente:
    sync_fase4_alertas_to_hallazgos(db, proyecto_id)
    recalcular_justificaciones(evaluacion)
    db.commit()
    db.refresh(evaluacion)
    
    return {
        "success": True,
        "mensaje": "Auditoría heurística completada. Se sincronizaron las alertas y estándares visuales de las pantallas de Fase 4.",
        "dictamen": evaluacion.conclusion_texto
    }

# -------------------------------------------------------------
# SERVICIOS PARA ENCUESTA PÚBLICA VISAWI DESATENDIDA (OPCIÓN B)
# -------------------------------------------------------------
# RESOLVER DE EVALUACION Y PROYECTO (POR TOKEN O POR ID NUMERICO)
# -----------------------------------------------------------------
def resolver_evaluacion_y_proyecto(db: Session, token_or_id: Any):
    from app.models.project_model import Proyecto
    from fastapi import HTTPException

    token_str = str(token_or_id).strip()
    evaluacion = None
    proyecto = None

    if token_str and not token_str.isdigit():
        evaluacion = db.query(EvaluacionEstetica).filter(EvaluacionEstetica.encuesta_token == token_str).first()
        if evaluacion:
            proyecto = db.query(Proyecto).filter(Proyecto.id == evaluacion.proyecto_id).first()

    if not proyecto or not evaluacion:
        raise HTTPException(
            status_code=404,
            detail="Cuestionario no encontrado. Verifica que el enlace sea correcto o solicita un nuevo enlace al evaluador."
        )

    return proyecto, evaluacion


def get_public_visawi_survey(db: Session, token_or_id: Any) -> dict:
    from fastapi import HTTPException

    proyecto, evaluacion = resolver_evaluacion_y_proyecto(db, token_or_id)
    proyecto_id = proyecto.id

    encuesta_activa = getattr(evaluacion, "encuesta_activa", True)
    if encuesta_activa is None:
        encuesta_activa = True

    total_meta = getattr(evaluacion, "total_respuestas", 12) or 12
    completadas = getattr(evaluacion, "respuestas_completadas", 0) or 0
    auto_cerrar = getattr(evaluacion, "auto_cerrar_cupo", True)
    cupo_alcanzado = False

    # Regla de cupo máximo
    if auto_cerrar and completadas >= total_meta and total_meta > 0:
        cupo_alcanzado = True
        encuesta_activa = False
        mensaje_cierre = f"Se ha completado el cupo máximo de participantes ({completadas} de {total_meta} respuestas requeridas) para este proyecto."
    elif not encuesta_activa:
        mensaje_cierre = "La recepción de respuestas para este proyecto ha concluido o se encuentra temporalmente pausada por el equipo de diseño."
    else:
        mensaje_cierre = None

    if not encuesta_activa:
        return {
            "proyecto_id": proyecto.id,
            "proyecto_nombre": proyecto.nombre,
            "proyecto_tipo": proyecto.tipo.value if hasattr(proyecto.tipo, "value") else str(proyecto.tipo),
            "pantallas": [],
            "dimensiones": [],
            "items": [],
            "escala": [],
            "server_network_ip": get_local_ip(),
            "encuesta_activa": False,
            "encuesta_token": evaluacion.encuesta_token,
            "auto_cerrar_cupo": auto_cerrar,
            "total_respuestas": total_meta,
            "respuestas_completadas": completadas,
            "cupo_alcanzado": cupo_alcanzado,
            "mensaje_cierre": mensaje_cierre
        }

    pantallas_res = get_pantallas_fase4_summary(db, proyecto_id)
    pantallas_public = []
    for p in pantallas_res:
        if isinstance(p, dict):
            pantallas_public.append({
                "id": p.get("id"),
                "nombre_pantalla": p.get("nombre_pantalla", "Pantalla"),
                "archivo_url": p.get("archivo_url"),
                "estado_diseno": p.get("estado_diseno", "aprobado")
            })
        else:
            pantallas_public.append({
                "id": getattr(p, "id", 0),
                "nombre_pantalla": getattr(p, "nombre_pantalla", "Pantalla"),
                "archivo_url": getattr(p, "archivo_url", None),
                "estado_diseno": getattr(p, "estado_diseno", "aprobado")
            })


    dimensiones_info = [
        {
            "nombre": "Simplicidad",
            "descripcion": "Facilidad de uso, claridad en la jerarquía y ausencia de elementos superfluos que saturen la percepción.",
            "items_count": 5
        },
        {
            "nombre": "Diversidad",
            "descripcion": "Variedad, agilidad visual, creatividad y dinamismo que mantienen cautivo el interés del usuario.",
            "items_count": 5
        },
        {
            "nombre": "Colorido",
            "descripcion": "Atractivo, combinación armónica y ejecución cromática de todos los componentes visuales.",
            "items_count": 4
        },
        {
            "nombre": "Artesanía",
            "descripcion": "Cuidado en el diseño, profesionalismo, actualidad y coherencia conceptual de la interfaz.",
            "items_count": 4
        }
    ]

    escala_likert = [
        {"valor": 1, "etiqueta": "Totalmente en desacuerdo", "corta": "TD (1)"},
        {"valor": 2, "etiqueta": "En desacuerdo", "corta": "D (2)"},
        {"valor": 3, "etiqueta": "Ligeramente en desacuerdo", "corta": "LD (3)"},
        {"valor": 4, "etiqueta": "Ni de acuerdo ni en desacuerdo", "corta": "ND (4)"},
        {"valor": 5, "etiqueta": "Ligeramente de acuerdo", "corta": "LA (5)"},
        {"valor": 6, "etiqueta": "De acuerdo", "corta": "A (6)"},
        {"valor": 7, "etiqueta": "Totalmente de acuerdo", "corta": "TA (7)"}
    ]

    return {
        "proyecto_id": proyecto.id,
        "proyecto_nombre": proyecto.nombre,
        "proyecto_tipo": proyecto.tipo.value if hasattr(proyecto.tipo, "value") else str(proyecto.tipo),
        "pantallas": pantallas_public,
        "dimensiones": dimensiones_info,
        "items": DEFAULT_VISAWI_ITEMS,
        "escala": escala_likert,
        "server_network_ip": get_local_ip(),
        "encuesta_activa": True,
        "encuesta_token": evaluacion.encuesta_token,
        "auto_cerrar_cupo": auto_cerrar,
        "total_respuestas": total_meta,
        "respuestas_completadas": completadas,
        "cupo_alcanzado": False,
        "mensaje_cierre": None
    }

def registrar_respuesta_visawi_publica(db: Session, token_or_id: Any, payload: VisawiEncuestaRespuestaInput) -> dict:
    from fastapi import HTTPException
    
    proyecto, evaluacion = resolver_evaluacion_y_proyecto(db, token_or_id)
    proyecto_id = proyecto.id

    # Validar si la encuesta está activa
    if not getattr(evaluacion, "encuesta_activa", True):
        raise HTTPException(
            status_code=403,
            detail="La recepción de respuestas para este proyecto está cerrada. No se pueden registrar nuevas evaluaciones."
        )

    # Validar cupo
    total_meta = getattr(evaluacion, "total_respuestas", 12) or 12
    completadas = getattr(evaluacion, "respuestas_completadas", 0) or 0
    auto_cerrar = getattr(evaluacion, "auto_cerrar_cupo", True)
    if auto_cerrar and completadas >= total_meta and total_meta > 0:
        raise HTTPException(
            status_code=403,
            detail=f"Cupo completo: ya se recibieron las {completadas} de {total_meta} evaluaciones requeridas para este proyecto."
        )

    # Validar que payload contenga respuestas para los 18 reactivos
    respuestas = payload.respuestas or {}
    if len(respuestas) < 18:
        raise HTTPException(
            status_code=400,
            detail=f"Cuestionario incompleto: se respondieron {len(respuestas)} de 18 reactivos obligatorios."
        )

    # Llamar al registro psicométrico oficial (calcula inversión y actualiza promedios en BD)
    eval_actualizada = registrar_respuesta_visawi(db, proyecto_id, payload)
    
    # Si tras este registro se alcanzó el cupo y auto_cerrar_cupo está activo, marcar como cerrada
    if auto_cerrar and eval_actualizada.respuestas_completadas >= total_meta:
        eval_actualizada.encuesta_activa = False
        db.commit()
        db.refresh(eval_actualizada)
    
    # Obtener la última encuesta guardada
    ultima_encuesta = db.query(EvaluacionVisawiEncuesta).filter(
        EvaluacionVisawiEncuesta.evaluacion_id == evaluacion.id
    ).order_by(EvaluacionVisawiEncuesta.id.desc()).first()

    return {
        "success": True,
        "mensaje": "¡Muchas gracias! Tu evaluación estética VisAWI ha sido registrada con éxito.",
        "encuesta_id": ultima_encuesta.id if ultima_encuesta else 0,
        "evaluador_nombre": ultima_encuesta.evaluador_nombre if ultima_encuesta else "Participante Anónimo",
        "evaluador_rol": ultima_encuesta.evaluador_rol if ultima_encuesta else "Participante Anónimo",
        "score_simplicidad": ultima_encuesta.score_simplicidad if ultima_encuesta else 0.0,
        "score_claridad": ultima_encuesta.score_claridad if ultima_encuesta else 0.0,
        "score_diversidad": ultima_encuesta.score_diversidad if ultima_encuesta else 0.0,
        "score_armonia": ultima_encuesta.score_armonia if ultima_encuesta else 0.0,
        "score_global": ultima_encuesta.score_global if ultima_encuesta else 0.0,
        "total_evaluaciones_proyecto": len(eval_actualizada.visawi_encuestas) if eval_actualizada.visawi_encuestas else 1
    }



def toggle_encuesta_activa(db: Session, proyecto_id: int) -> EvaluacionEstetica:
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    actual = getattr(evaluacion, "encuesta_activa", True)
    if actual is None:
        actual = True
    evaluacion.encuesta_activa = not actual
    db.commit()
    db.refresh(evaluacion)
    return get_or_create_evaluacion(db, proyecto_id)

def regenerar_enlace_encuesta(db: Session, proyecto_id: int) -> EvaluacionEstetica:
    evaluacion = get_or_create_evaluacion(db, proyecto_id)
    evaluacion.encuesta_token = _generate_visawi_token()
    db.commit()
    db.refresh(evaluacion)
    return get_or_create_evaluacion(db, proyecto_id)

"""
Servicio para la generación de paletas y tokens cromáticos basados en Material Design 3 (Material You).
Implementa la especificación HCT (Hue, Chroma, Tone) y Dynamic Color desarrollada por Google.
"""

from typing import List, Dict, Optional, Tuple, Any
import base64
import io
import re
from PIL import Image

from materialyoucolor.hct import Hct
from materialyoucolor.blend.blend import Blend
from materialyoucolor.palettes.tonal_palette import TonalPalette
from materialyoucolor.dynamiccolor.material_dynamic_colors import MaterialDynamicColors as mdc
from materialyoucolor.scheme.scheme_tonal_spot import SchemeTonalSpot
from materialyoucolor.scheme.scheme_vibrant import SchemeVibrant
from materialyoucolor.scheme.scheme_expressive import SchemeExpressive
from materialyoucolor.scheme.scheme_fidelity import SchemeFidelity
from materialyoucolor.scheme.scheme_content import SchemeContent
from materialyoucolor.scheme.scheme_neutral import SchemeNeutral
from materialyoucolor.scheme.scheme_monochrome import SchemeMonochrome
from materialyoucolor.scheme.scheme_fruit_salad import SchemeFruitSalad
from materialyoucolor.scheme.scheme_rainbow import SchemeRainbow
from materialyoucolor.quantize import QuantizeCelebi
from materialyoucolor.score.score import Score

from app.schemas.diseno_visual_schema import (
    MaterialYouGenerateRequest,
    MaterialYouGenerateResponse,
    MaterialYouColorToken,
    MaterialYouHCT,
)


class MaterialYouService:
    """
    Motor de generación de paletas y tokens de diseño basado en Material Design 3.
    """

    SCHEME_VARIANTS = {
        "TONAL_SPOT": SchemeTonalSpot,
        "VIBRANT": SchemeVibrant,
        "EXPRESSIVE": SchemeExpressive,
        "FIDELITY": SchemeFidelity,
        "CONTENT": SchemeContent,
        "NEUTRAL": SchemeNeutral,
        "MONOCHROME": SchemeMonochrome,
        "FRUIT_SALAD": SchemeFruitSalad,
        "RAINBOW": SchemeRainbow,
    }

    # Definición canónica de tokens de Material You con su mapeo al Design System del proyecto
    TOKEN_DEFINITIONS = [
        # Primarios
        {
            "id": "primary",
            "prop": mdc.primary,
            "nombre": "Color Primario",
            "token_name": "md.sys.color.primary",
            "uso": "Principal",
            "group": "primary"
        },
        {
            "id": "on_primary",
            "prop": mdc.on_primary,
            "nombre": "Texto sobre Primario",
            "token_name": "md.sys.color.on-primary",
            "uso": "Texto principal",
            "group": "primary"
        },
        {
            "id": "primary_container",
            "prop": mdc.primary_container,
            "nombre": "Contenedor Primario",
            "token_name": "md.sys.color.primary-container",
            "uso": "Acento",
            "group": "primary"
        },
        {
            "id": "on_primary_container",
            "prop": mdc.on_primary_container,
            "nombre": "Texto sobre Cont. Primario",
            "token_name": "md.sys.color.on-primary-container",
            "uso": "Texto principal",
            "group": "primary"
        },
        # Secundarios
        {
            "id": "secondary",
            "prop": mdc.secondary,
            "nombre": "Color Secundario",
            "token_name": "md.sys.color.secondary",
            "uso": "Secundario",
            "group": "secondary"
        },
        {
            "id": "on_secondary",
            "prop": mdc.on_secondary,
            "nombre": "Texto sobre Secundario",
            "token_name": "md.sys.color.on-secondary",
            "uso": "Texto principal",
            "group": "secondary"
        },
        {
            "id": "secondary_container",
            "prop": mdc.secondary_container,
            "nombre": "Contenedor Secundario",
            "token_name": "md.sys.color.secondary-container",
            "uso": "Acento",
            "group": "secondary"
        },
        {
            "id": "on_secondary_container",
            "prop": mdc.on_secondary_container,
            "nombre": "Texto sobre Cont. Secundario",
            "token_name": "md.sys.color.on-secondary-container",
            "uso": "Texto principal",
            "group": "secondary"
        },
        # Terciarios
        {
            "id": "tertiary",
            "prop": mdc.tertiary,
            "nombre": "Color Terciario",
            "token_name": "md.sys.color.tertiary",
            "uso": "Acento",
            "group": "tertiary"
        },
        {
            "id": "on_tertiary",
            "prop": mdc.on_tertiary,
            "nombre": "Texto sobre Terciario",
            "token_name": "md.sys.color.on-tertiary",
            "uso": "Texto principal",
            "group": "tertiary"
        },
        {
            "id": "tertiary_container",
            "prop": mdc.tertiary_container,
            "nombre": "Contenedor Terciario",
            "token_name": "md.sys.color.tertiary-container",
            "uso": "Acento",
            "group": "tertiary"
        },
        # Superficies y Fondo
        {
            "id": "surface",
            "prop": mdc.surface,
            "nombre": "Superficie Base",
            "token_name": "md.sys.color.surface",
            "uso": "Superficie",
            "group": "surface"
        },
        {
            "id": "on_surface",
            "prop": mdc.on_surface,
            "nombre": "Texto sobre Superficie",
            "token_name": "md.sys.color.on-surface",
            "uso": "Texto principal",
            "group": "surface"
        },
        {
            "id": "surface_container",
            "prop": mdc.surface_container,
            "nombre": "Contenedor de Superficie",
            "token_name": "md.sys.color.surface-container",
            "uso": "Superficie",
            "group": "surface"
        },
        {
            "id": "surface_container_highest",
            "prop": mdc.surface_container_highest,
            "nombre": "Contenedor Superficie Alto",
            "token_name": "md.sys.color.surface-container-highest",
            "uso": "Superficie",
            "group": "surface"
        },
        {
            "id": "background",
            "prop": mdc.background,
            "nombre": "Fondo General",
            "token_name": "md.sys.color.background",
            "uso": "Fondo",
            "group": "surface"
        },
        {
            "id": "on_background",
            "prop": mdc.on_background,
            "nombre": "Texto sobre Fondo",
            "token_name": "md.sys.color.on-background",
            "uso": "Texto principal",
            "group": "surface"
        },
        # Bordes / Contornos
        {
            "id": "outline",
            "prop": mdc.outline,
            "nombre": "Borde Principal",
            "token_name": "md.sys.color.outline",
            "uso": "Borde",
            "group": "outline"
        },
        {
            "id": "outline_variant",
            "prop": mdc.outline_variant,
            "nombre": "Borde Suave / Divisor",
            "token_name": "md.sys.color.outline-variant",
            "uso": "Borde",
            "group": "outline"
        },
        # Superficies Variantes e Inversas
        {
            "id": "surface_variant",
            "prop": mdc.surface_variant,
            "nombre": "Superficie Variante",
            "token_name": "md.sys.color.surface-variant",
            "uso": "Superficie",
            "group": "surface"
        },
        {
            "id": "on_surface_variant",
            "prop": mdc.on_surface_variant,
            "nombre": "Texto sobre Sup. Variante",
            "token_name": "md.sys.color.on-surface-variant",
            "uso": "Texto secundario",
            "group": "surface"
        },
        {
            "id": "inverse_surface",
            "prop": mdc.inverse_surface,
            "nombre": "Superficie Inversa",
            "token_name": "md.sys.color.inverse-surface",
            "uso": "Superficie",
            "group": "surface"
        },
        {
            "id": "inverse_on_surface",
            "prop": mdc.inverse_on_surface,
            "nombre": "Texto sobre Sup. Inversa",
            "token_name": "md.sys.color.inverse-on-surface",
            "uso": "Texto principal",
            "group": "surface"
        },
        {
            "id": "inverse_primary",
            "prop": mdc.inverse_primary,
            "nombre": "Primario Inverso",
            "token_name": "md.sys.color.inverse-primary",
            "uso": "Acento",
            "group": "primary"
        },
        # Estados / Error
        {
            "id": "error",
            "prop": mdc.error,
            "nombre": "Color Error",
            "token_name": "md.sys.color.error",
            "uso": "Error",
            "group": "error"
        },
        {
            "id": "on_error",
            "prop": mdc.on_error,
            "nombre": "Texto sobre Error",
            "token_name": "md.sys.color.on-error",
            "uso": "Texto principal",
            "group": "error"
        },
    ]

    STANDARD_TONES = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 99, 100]

    @staticmethod
    def _normalize_hex(hex_str: str) -> str:
        """Limpia y valida un código hexadecimal a formato #RRGGBB."""
        clean = hex_str.strip().lstrip("#")
        if len(clean) == 3:
            clean = "".join([c * 2 for c in clean])
        elif len(clean) == 8:
            clean = clean[:6]
        if not re.fullmatch(r"[0-9a-fA-F]{6}", clean):
            clean = "2563EB"
        return f"#{clean.upper()}"

    @classmethod
    def _hex_to_argb(cls, hex_str: str) -> int:
        """Convierte un string HEX (#RRGGBB) a entero ARGB con alfa 0xFF."""
        norm = cls._normalize_hex(hex_str).lstrip("#")
        return 0xFF000000 | int(norm, 16)

    @staticmethod
    def _argb_to_hex(argb: int) -> str:
        """Convierte un entero ARGB a formato HEX #RRGGBB estándar."""
        return f"#{argb & 0xFFFFFF:06X}"

    @classmethod
    def _pick_best_on_color(cls, bg_hex: str, pal: TonalPalette) -> str:
        """Selecciona el color 'on_*' con mayor distancia perceptual de Tono HCT sobre bg_hex."""
        bg_tone = Hct.from_int(cls._hex_to_argb(bg_hex)).tone
        candidates = [
            "#FFFFFF",
            cls._argb_to_hex(pal.tone(99)),
            cls._argb_to_hex(pal.tone(95)),
            cls._argb_to_hex(pal.tone(10)),
            cls._argb_to_hex(pal.tone(5)),
            "#0F172A",
        ]
        return max(
            candidates,
            key=lambda c: abs(bg_tone - Hct.from_int(cls._hex_to_argb(c)).tone),
        )

    @classmethod
    def extract_color_from_image(cls, image_base64: str) -> str:
        """
        Extrae el color predominante y armónico de una imagen en base64
        utilizando cuantización Celebi y puntuación perceptual de Google.
        """
        try:
            # Remover cabecera data URI si existe (ej. data:image/png;base64,...)
            if "," in image_base64:
                image_base64 = image_base64.split(",", 1)[1]

            image_bytes = base64.b64decode(image_base64)
            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

            # Redimensionar para optimizar procesamiento si es muy grande
            img.thumbnail((128, 128))

            pixels = [
                img.getpixel((x, y))
                for y in range(img.height)
                for x in range(img.width)
            ]

            quantized = QuantizeCelebi(pixels, 128)
            ranked_colors = Score.score(quantized)

            if ranked_colors:
                return cls._argb_to_hex(ranked_colors[0])
            return "#2563EB"
        except Exception as e:
            # Si falla la extracción, retornar fallback seguro
            return "#2563EB"

    @classmethod
    def generate_palette(cls, req: MaterialYouGenerateRequest) -> MaterialYouGenerateResponse:
        """
        Genera el conjunto de tokens de diseño y paletas tonales según Material Design 3.
        """
        # 1. Determinar el color base (desde imagen o desde hex)
        if req.image_base64 and len(req.image_base64.strip()) > 50:
            source_hex = cls.extract_color_from_image(req.image_base64)
        else:
            source_hex = cls._normalize_hex(req.base_hex)

        source_argb = cls._hex_to_argb(source_hex)
        hct = Hct.from_int(source_argb)

        # 2. Seleccionar la variante de esquema
        variant_key = (req.variant or "TONAL_SPOT").upper()
        scheme_class = cls.SCHEME_VARIANTS.get(variant_key, SchemeTonalSpot)

        is_dark = (req.mode or "light").lower() == "dark"
        contrast_level = float(req.contrast_level or 0.0)
        contrast_level = max(-1.0, min(1.0, contrast_level))

        # 3. Instanciar el esquema dinámico de Material 3
        scheme = scheme_class(hct, is_dark=is_dark, contrast_level=contrast_level)

        # 4. Generar tokens mapeados a ColorItem y diccionario de acceso rápido
        colores: List[MaterialYouColorToken] = []
        tokens_map: Dict[str, str] = {}
        for idx, token_def in enumerate(cls.TOKEN_DEFINITIONS):
            try:
                dynamic_prop = token_def["prop"]
                token_argb = dynamic_prop.get_argb(scheme)
                hex_value = cls._argb_to_hex(token_argb)

                token_id = token_def["id"]
                tokens_map[token_id] = hex_value

                colores.append(
                    MaterialYouColorToken(
                        hex_code=hex_value,
                        nombre=token_def["nombre"],
                        token_name=token_def["token_name"],
                        uso=token_def["uso"],
                        orden=idx,
                        group=token_def.get("group")
                    )
                )
            except Exception:
                continue

        # 4b. Generar tokens semánticos de extensión armonizados (Éxito, Advertencia, Información)
        # Sigue la recomendación oficial de Google M3 para Custom Color Harmonization
        semantic_configs = [
            {
                "id": "success",
                "base_argb": 0xFF10B981,  # Verde esmeralda base
                "nombre": "Color Éxito",
                "token_name": "md.sys.color.success",
                "uso": "Éxito",
                "group": "semantic",
                "tone_main": 80 if is_dark else 35,
                "tone_on": 20 if is_dark else 100,
                "on_name": "Texto sobre Éxito",
                "on_token": "md.sys.color.on-success"
            },
            {
                "id": "warning",
                "base_argb": 0xFFF59E0B,  # Ámbar base
                "nombre": "Color Advertencia",
                "token_name": "md.sys.color.warning",
                "uso": "Advertencia",
                "group": "semantic",
                "tone_main": 80 if is_dark else 38,
                "tone_on": 20 if is_dark else 100,
                "on_name": "Texto sobre Advertencia",
                "on_token": "md.sys.color.on-warning"
            },
            {
                "id": "info",
                "base_argb": 0xFF0284C7,  # Celeste base
                "nombre": "Color Información",
                "token_name": "md.sys.color.info",
                "uso": "Información",
                "group": "semantic",
                "tone_main": 80 if is_dark else 40,
                "tone_on": 20 if is_dark else 100,
                "on_name": "Texto sobre Información",
                "on_token": "md.sys.color.on-info"
            }
        ]

        semantic_palettes: Dict[str, TonalPalette] = {}
        for s_idx, s_conf in enumerate(semantic_configs, start=len(colores)):
            try:
                harmonized = Blend.harmonize(s_conf["base_argb"], source_argb)
                pal = TonalPalette.from_int(harmonized)
                semantic_palettes[s_conf["id"]] = pal

                main_hex = cls._argb_to_hex(pal.tone(s_conf["tone_main"]))
                on_hex = cls._argb_to_hex(pal.tone(s_conf["tone_on"]))

                tokens_map[s_conf["id"]] = main_hex
                tokens_map[f"on_{s_conf['id']}"] = on_hex

                colores.append(
                    MaterialYouColorToken(
                        hex_code=main_hex,
                        nombre=s_conf["nombre"],
                        token_name=s_conf["token_name"],
                        uso=s_conf["uso"],
                        orden=s_idx,
                        group=s_conf["group"]
                    )
                )
                colores.append(
                    MaterialYouColorToken(
                        hex_code=on_hex,
                        nombre=s_conf["on_name"],
                        token_name=s_conf["on_token"],
                        uso="Texto principal",
                        orden=s_idx + 1,
                        group=s_conf["group"]
                    )
                )
            except Exception as sem_err:
                continue

        # 5. Generar familias de paletas tonales completas (0 a 100)
        tonal_palettes: Dict[str, Dict[int, str]] = {
            "primary": {
                t: cls._argb_to_hex(scheme.primary_palette.tone(t))
                for t in cls.STANDARD_TONES
            },
            "secondary": {
                t: cls._argb_to_hex(scheme.secondary_palette.tone(t))
                for t in cls.STANDARD_TONES
            },
            "tertiary": {
                t: cls._argb_to_hex(scheme.tertiary_palette.tone(t))
                for t in cls.STANDARD_TONES
            },
            "neutral": {
                t: cls._argb_to_hex(scheme.neutral_palette.tone(t))
                for t in cls.STANDARD_TONES
            },
            "neutral_variant": {
                t: cls._argb_to_hex(scheme.neutral_variant_palette.tone(t))
                for t in cls.STANDARD_TONES
            },
            "error": {
                t: cls._argb_to_hex(scheme.error_palette.tone(t))
                for t in cls.STANDARD_TONES
            },
        }

        # Añadir paletas tonales semánticas
        for s_id, s_pal in semantic_palettes.items():
            tonal_palettes[s_id] = {
                t: cls._argb_to_hex(s_pal.tone(t))
                for t in cls.STANDARD_TONES
            }

        # 6. Aplicar colores anclados del Manual de Marca (multi-semilla) recalculando pares on_* y contenedores
        if req.pinned_colors:
            cls._apply_pinned_colors(
                colores=colores,
                tokens_map=tokens_map,
                tonal_palettes=tonal_palettes,
                pinned_colors=req.pinned_colors,
                is_dark=is_dark
            )

        return MaterialYouGenerateResponse(
            source_hex=source_hex,
            hct=MaterialYouHCT(
                hue=round(hct.hue, 2),
                chroma=round(hct.chroma, 2),
                tone=round(hct.tone, 2)
            ),
            variant=variant_key,
            mode="dark" if is_dark else "light",
            contrast_level=contrast_level,
            colores=colores,
            tokens=tokens_map,
            tonal_palettes=tonal_palettes
        )

    @classmethod
    def _apply_pinned_colors(
        cls,
        colores: List[MaterialYouColorToken],
        tokens_map: Dict[str, str],
        tonal_palettes: Dict[str, Dict[int, str]],
        pinned_colors: Dict[str, str],
        is_dark: bool
    ) -> None:
        """
        Aplica colores anclados del manual de marca sobre los tokens de Material You
        recalculando paletas tonales y pares de contraste (on_*, containers).
        """
        role_to_token_id = {
            "principal": "primary",
            "primary": "primary",
            "secundario": "secondary",
            "secondary": "secondary",
            "acento": "tertiary",
            "terciario": "tertiary",
            "tertiary": "tertiary",
            "fondo": "background",
            "background": "background",
            "superficie": "surface",
            "surface": "surface",
            "borde": "outline",
            "outline": "outline",
            "texto principal": "on_surface",
            "texto secundario": "on_surface_variant",
            "éxito": "success",
            "exito": "success",
            "success": "success",
            "advertencia": "warning",
            "warning": "warning",
            "error": "error",
            "información": "info",
            "informacion": "info",
            "info": "info",
        }

        def set_token(token_id: str, hex_val: str) -> None:
            tokens_map[token_id] = hex_val
            clean_id = token_id.replace("_", "-")
            target_name = f"md.sys.color.{clean_id}"
            for item in colores:
                if item.token_name == target_name:
                    item.hex_code = hex_val

        for raw_key, raw_hex in pinned_colors.items():
            if not raw_key or not raw_hex:
                continue
            clean_hex = raw_hex.strip()
            if not re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", clean_hex):
                continue

            norm_hex = cls._normalize_hex(clean_hex)
            argb = cls._hex_to_argb(norm_hex)
            hct_val = Hct.from_int(argb)
            pal = TonalPalette.from_int(argb)
            mapped_id = role_to_token_id.get(raw_key.strip().lower(), raw_key.strip().lower())

            if mapped_id in ("primary", "secondary", "tertiary"):
                set_token(mapped_id, norm_hex)
                tonal_palettes[mapped_id] = {
                    t: cls._argb_to_hex(pal.tone(t)) for t in cls.STANDARD_TONES
                }
                on_hex = cls._pick_best_on_color(norm_hex, pal)
                set_token(f"on_{mapped_id}", on_hex)
                container_hex = cls._argb_to_hex(pal.tone(30 if is_dark else 90))
                set_token(f"{mapped_id}_container", container_hex)
                if mapped_id in ("primary", "secondary"):
                    on_cont_hex = cls._pick_best_on_color(container_hex, pal)
                    set_token(f"on_{mapped_id}_container", on_cont_hex)
            elif mapped_id in ("surface", "background"):
                # Adaptación tonal si la polaridad del color del manual no coincide con el tema
                polarity_conflict = (is_dark and hct_val.tone > 55) or (not is_dark and hct_val.tone < 45)
                if polarity_conflict:
                    adapted_tone = (6 if mapped_id == "background" else 12) if is_dark else (98 if mapped_id == "background" else 99)
                    final_hex = cls._argb_to_hex(pal.tone(adapted_tone))
                    tonal_palettes["neutral"] = {
                        t: cls._argb_to_hex(pal.tone(t)) for t in cls.STANDARD_TONES
                    }
                else:
                    final_hex = norm_hex
                set_token(mapped_id, final_hex)
                on_hex = cls._pick_best_on_color(final_hex, pal)
                set_token(f"on_{mapped_id}", on_hex)
            elif mapped_id in ("on_surface", "on_surface_variant", "outline"):
                polarity_conflict = (is_dark and hct_val.tone < 45) or (not is_dark and hct_val.tone > 60)
                if polarity_conflict:
                    if mapped_id == "outline":
                        adapted_tone = 60 if is_dark else 50
                    else:
                        adapted_tone = 90 if is_dark else 15
                    final_hex = cls._argb_to_hex(pal.tone(adapted_tone))
                else:
                    final_hex = norm_hex
                set_token(mapped_id, final_hex)
            elif mapped_id in ("success", "warning", "error", "info"):
                set_token(mapped_id, norm_hex)
                tonal_palettes[mapped_id] = {
                    t: cls._argb_to_hex(pal.tone(t)) for t in cls.STANDARD_TONES
                }
                on_hex = cls._pick_best_on_color(norm_hex, pal)
                set_token(f"on_{mapped_id}", on_hex)
            else:
                set_token(mapped_id, norm_hex)

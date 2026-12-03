from pydantic import BaseModel
from typing import Optional, List, Dict

# Config schemas
class DisenoVisualConfigBase(BaseModel):
    fuente_principal: Optional[str] = None
    fuente_secundaria: Optional[str] = None
    estilo_iconos: Optional[str] = None
    libreria_iconos: Optional[str] = "Bootstrap Icons"
    grosor_iconos: Optional[float] = 1.5
    escala_espaciado_base: Optional[int] = 8
    radio_borde_base: Optional[int] = 8
    grid_columnas: Optional[int] = 12
    grid_gutter: Optional[int] = 16
    escala_base: Optional[int] = 16
    escala_ratio: Optional[float] = 1.25
    baseline_grid_step: Optional[int] = 4
    arquetipo: Optional[str] = "saas"
    pasos_completados: Optional[Dict[str, bool]] = None

class DisenoVisualConfigCreate(DisenoVisualConfigBase):
    proyecto_id: int

class DisenoVisualConfigResponse(DisenoVisualConfigBase):
    id: int
    proyecto_id: int
    class Config:
        from_attributes = True

# Color schemas
class ColorItemBase(BaseModel):
    hex_code: str
    nombre: str
    token_name: Optional[str] = None
    uso: str
    orden: Optional[int] = 0

class ColorItemCreate(ColorItemBase):
    proyecto_id: int

class ColorItemUpdate(ColorItemBase):
    pass

class ColorItemResponse(ColorItemBase):
    id: int
    proyecto_id: int
    class Config:
        from_attributes = True

# Typography schemas
class TypographyItemBase(BaseModel):
    estilo: str
    tamano_px: int
    peso: str
    interlineado: float
    tipo_fuente: Optional[str] = "Principal"
    orden: Optional[int] = 0
    letter_spacing: Optional[float] = None
    line_height_px: Optional[int] = None

class TypographyItemCreate(TypographyItemBase):
    proyecto_id: int

class TypographyItemUpdate(TypographyItemBase):
    pass

class TypographyItemResponse(TypographyItemBase):
    id: int
    proyecto_id: int
    class Config:
        from_attributes = True

# Icon schemas
class IconItemBase(BaseModel):
    nombre: str
    token_name: str
    svg_content: str
    estilo: Optional[str] = None

class IconItemCreate(IconItemBase):
    proyecto_id: int

class IconItemUpdate(IconItemBase):
    pass

class IconItemResponse(IconItemBase):
    id: int
    proyecto_id: int
    class Config:
        from_attributes = True

# Combined Response
class DisenoVisualCompletoResponse(BaseModel):
    config: Optional[DisenoVisualConfigResponse]
    colores: List[ColorItemResponse]
    tipografias: List[TypographyItemResponse]
    iconos: List[IconItemResponse]

# MSSBOA Optimization Schemas
class MSSBOAOptimizeRequest(BaseModel):
    base_hex: str = "#2563EB"
    harmony_type: Optional[str] = "Complementary"
    mode: Optional[str] = "light"
    wcag_target: Optional[str] = "AA"
    population_size: Optional[int] = 30
    max_iterations: Optional[int] = 50
    seed: Optional[int] = None

class MSSBOAOptimizedColor(BaseModel):
    hex_code: str
    nombre: str
    token_name: str
    uso: str
    orden: int

class MSSBOAAestheticMetrics(BaseModel):
    contrast_score: float
    harmony_score: float
    diversity_score: float
    fitness_score: float
    min_contrast: float
    wcag_compliant: bool
    harmony_template: str
    theme_mode: str

class MSSBOAOptimizeResponse(BaseModel):
    colores: List[MSSBOAOptimizedColor]
    metrics: MSSBOAAestheticMetrics
    iterations: int
    population_size: int
    execution_time_ms: float
    convergence_history: List[float]

# Material Design 3 (Material You) Schemas
class MaterialYouGenerateRequest(BaseModel):
    base_hex: str = "#2563EB"
    variant: Optional[str] = "TONAL_SPOT"  # TONAL_SPOT, VIBRANT, EXPRESSIVE, FIDELITY, CONTENT, NEUTRAL, MONOCHROME, FRUIT_SALAD, RAINBOW
    mode: Optional[str] = "light"  # light, dark
    contrast_level: Optional[float] = 0.0  # -1.0 to 1.0 (0.0 standard, 0.5 medium, 1.0 high)
    image_base64: Optional[str] = None  # Optional base64 encoded image to extract dominant brand color

class MaterialYouColorToken(BaseModel):
    hex_code: str
    nombre: str
    token_name: str
    uso: str
    orden: int
    group: Optional[str] = None

class MaterialYouHCT(BaseModel):
    hue: float
    chroma: float
    tone: float

class MaterialYouTonalPalette(BaseModel):
    tones: dict[int, str]

class MaterialYouGenerateResponse(BaseModel):
    source_hex: str
    hct: MaterialYouHCT
    variant: str
    mode: str
    contrast_level: float
    colores: List[MaterialYouColorToken]
    tokens: Optional[dict[str, str]] = None
    tonal_palettes: Optional[dict[str, dict[int, str]]] = None



from pydantic import BaseModel, Field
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
    escala_espaciado_base: Optional[int] = Field(default=8, ge=1, le=128)
    radio_borde_base: Optional[int] = Field(default=8, ge=0, le=9999)
    grid_columnas: Optional[int] = Field(default=12, ge=1, le=24)
    grid_gutter: Optional[int] = Field(default=16, ge=0, le=128)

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
    population_size: Optional[int] = 30
    max_iterations: Optional[int] = 50
    seed: Optional[int] = None
    pinned_colors: Optional[Dict[str, str]] = None

class MSSBOAOptimizedColor(BaseModel):
    hex_code: str
    nombre: str
    token_name: str
    uso: str
    orden: int

class MSSBOAAestheticMetrics(BaseModel):
    harmony_score: float
    diversity_score: float
    fitness_score: float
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
    pinned_colors: Optional[Dict[str, str]] = None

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


# Intelligent Layout Recommendation Schemas
class LayoutRecommendationValues(BaseModel):
    escala_espaciado_base: int
    radio_borde_base: int
    grid_columnas: int
    grid_gutter: int


class LayoutRecommendationAxis(BaseModel):
    id: str
    label: str
    score: int
    status: str
    rationale: str


class LayoutWireframeMetricsSummary(BaseModel):
    count: int
    avg_density: float
    avg_uniformity: float
    avg_simplicity: float


class LayoutRecommendationContext(BaseModel):
    plataforma: str
    arquetipo: str
    arquetipo_label: str
    baseline_grid_step: int
    escala_base: int
    fuente_principal: str
    font_category: str
    estilo_iconos: str
    theme_mode: str
    wireframe_metrics: Optional[LayoutWireframeMetricsSummary] = None


class LayoutRecommendationResponse(BaseModel):
    recommended: LayoutRecommendationValues
    overall_score: int
    axes: List[LayoutRecommendationAxis]
    context: LayoutRecommendationContext



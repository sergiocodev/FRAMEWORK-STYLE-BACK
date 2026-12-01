from pydantic import BaseModel, field_serializer
from typing import Optional, List
from datetime import datetime, timezone
from enum import Enum
from app.models.project_model import TipoProyecto, NivelDiseno, EstadoProyecto

class ClienteResponse(BaseModel):
    id: int
    nombre: str

    class Config:
        from_attributes = True

class ProyectoBase(BaseModel):
    nombre: str
    tipo: Optional[TipoProyecto] = TipoProyecto.nuevo
    cliente_id: Optional[int] = None
    cliente_nombre: Optional[str] = None
    plataforma: Optional[str] = None
    nivel_diseno_objetivo: Optional[NivelDiseno] = NivelDiseno.medio
    estado: Optional[EstadoProyecto] = EstadoProyecto.en_proceso

class ProyectoCreate(ProyectoBase):
    pass

class ProyectoUpdate(BaseModel):
    nombre: Optional[str] = None
    tipo: Optional[TipoProyecto] = None
    cliente_id: Optional[int] = None
    cliente_nombre: Optional[str] = None
    plataforma: Optional[str] = None
    nivel_diseno_objetivo: Optional[NivelDiseno] = None
    estado: Optional[EstadoProyecto] = None
    fase_actual_id: Optional[int] = None
    user_id: Optional[int] = None

class ProyectoResponse(ProyectoBase):
    id: int
    fase_actual_id: int
    user_id: int
    cliente: Optional[ClienteResponse] = None
    creado_en: datetime
    actualizado_en: Optional[datetime] = None

    @field_serializer("creado_en", "actualizado_en", when_used="json")
    def serialize_dt(self, dt: Optional[datetime]) -> Optional[str]:
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()

    class Config:
        from_attributes = True

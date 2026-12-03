import os
from typing import Optional
import uuid
import shutil
from sqlalchemy.orm import Session
from fastapi import HTTPException, UploadFile
from app.models.diseno_conceptual_model import (
    NodoPantalla, NodoConexion, ContenidoItem, Wireframe, WireframeChecklistItem,
    WireframeEvaluacion, DisenoConceptualConfig
)
from app.services import file_service
from app.schemas.diseno_conceptual_schema import (
    NodoPantallaCreate, NodoPantallaUpdate, NodoConexionCreate,
    ContenidoItemCreate, WireframeCreate, ContenidoItemUpdate, WireframeChecklistItemUpdate, WireframeChecklistItemCreate
)

# --- NODOS (PANTALLAS) ---
def get_nodos(db: Session, proyecto_id: int):
    return db.query(NodoPantalla).filter(NodoPantalla.proyecto_id == proyecto_id, NodoPantalla.fase_creacion == 2).all()

def create_nodo(db: Session, proyecto_id: int, nodo_data: NodoPantallaCreate):
    new_nodo = NodoPantalla(
        proyecto_id=proyecto_id,
        nombre=nodo_data.nombre,
        tipo=nodo_data.tipo,
        icono=nodo_data.icono,
        descripcion=nodo_data.descripcion,
        pos_x=nodo_data.pos_x,
        pos_y=nodo_data.pos_y,
        prioridad=nodo_data.prioridad,
        estado_verificacion=nodo_data.estado_verificacion,
        enlace_diseno_externo=nodo_data.enlace_diseno_externo
    )
    db.add(new_nodo)
    db.commit()
    db.refresh(new_nodo)
    
    if nodo_data.contenidos:
        for cont in nodo_data.contenidos:
            new_cont = ContenidoItem(
                proyecto_id=proyecto_id,
                nodo_id=new_nodo.id,
                tipo=cont.tipo,
                nombre=cont.nombre,
                detalle=cont.detalle,
                prioridad=cont.prioridad,
                archivo_id=cont.archivo_id,
                orden=cont.orden
            )
            db.add(new_cont)
        db.commit()
        db.refresh(new_nodo)
        
    return new_nodo

def update_nodo(db: Session, nodo_id: int, nodo_data: NodoPantallaUpdate):
    nodo = db.query(NodoPantalla).filter(NodoPantalla.id == nodo_id).first()
    if not nodo:
        raise HTTPException(status_code=404, detail="Nodo no encontrado")
        
    update_data = nodo_data.model_dump(exclude_unset=True, exclude={"contenidos"})
    for key, value in update_data.items():
        setattr(nodo, key, value)
        
    if nodo_data.contenidos is not None:
        db.query(ContenidoItem).filter(ContenidoItem.nodo_id == nodo_id).delete()
        for cont in nodo_data.contenidos:
            new_cont = ContenidoItem(
                proyecto_id=nodo.proyecto_id,
                nodo_id=nodo.id,
                tipo=cont.tipo,
                nombre=cont.nombre,
                detalle=cont.detalle,
                prioridad=cont.prioridad,
                archivo_id=cont.archivo_id,
                orden=cont.orden
            )
            db.add(new_cont)
            
    db.commit()
    db.refresh(nodo)
    return nodo

def delete_nodo(db: Session, nodo_id: int):
    nodo = db.query(NodoPantalla).filter(NodoPantalla.id == nodo_id).first()
    if not nodo:
        raise HTTPException(status_code=404, detail="Nodo no encontrado")
        
    db.delete(nodo)
    db.commit()
    return {"message": "Nodo eliminado correctamente"}

# --- CONEXIONES ---
def get_conexiones(db: Session, proyecto_id: int):
    return db.query(NodoConexion).filter(NodoConexion.proyecto_id == proyecto_id).all()

def create_conexion(db: Session, proyecto_id: int, conexion_data: NodoConexionCreate):
    new_conexion = NodoConexion(
        proyecto_id=proyecto_id,
        nodo_origen_id=conexion_data.nodo_origen_id,
        nodo_destino_id=conexion_data.nodo_destino_id,
        tipo_conexion=conexion_data.tipo_conexion
    )
    db.add(new_conexion)
    db.commit()
    db.refresh(new_conexion)
    return new_conexion

def delete_conexion(db: Session, conexion_id: int):
    conexion = db.query(NodoConexion).filter(NodoConexion.id == conexion_id).first()
    if not conexion:
        raise HTTPException(status_code=404, detail="Conexion no encontrada")
    db.delete(conexion)
    db.commit()
    return {"message": "Conexion eliminada correctamente"}

# --- INVENTARIO GLOBAL ---
def get_inventario(db: Session, proyecto_id: int):
    return db.query(ContenidoItem).filter(
        ContenidoItem.proyecto_id == proyecto_id, 
        ContenidoItem.nodo_id == None
    ).all()

def create_contenido_inventario(db: Session, proyecto_id: int, contenido_data: ContenidoItemCreate):
    new_cont = ContenidoItem(
        proyecto_id=proyecto_id,
        nodo_id=None,
        tipo=contenido_data.tipo,
        nombre=contenido_data.nombre,
        detalle=contenido_data.detalle,
        prioridad=contenido_data.prioridad,
        archivo_id=contenido_data.archivo_id,
        orden=contenido_data.orden
    )
    db.add(new_cont)
    db.commit()
    db.refresh(new_cont)
    return new_cont

# --- WIREFRAMES ---
def get_wireframes(db: Session, proyecto_id: int):
    return db.query(Wireframe).filter(Wireframe.proyecto_id == proyecto_id).all()

def create_wireframe(db: Session, proyecto_id: int, file: UploadFile, nodo_id: Optional[int] = None):
    from app.models.file_model import Archivo
    import uuid
    import shutil
    import os
    
    UPLOAD_DIR_WF = "uploads/wireframes/"
    os.makedirs(UPLOAD_DIR_WF, exist_ok=True)
    
    file_extension = file.filename.split(".")[-1] if "." in file.filename else "png"
    file_name = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(UPLOAD_DIR_WF, file_name)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    nuevo_archivo = Archivo(
        proyecto_id=proyecto_id,
        fase_id=2,
        contexto_tipo="wireframe",
        nombre_original=file.filename,
        ruta_almacenamiento=file_path,
        mime_type=file.content_type,
        tamano_bytes=os.path.getsize(file_path),
        subido_por=file_service.resolve_uploader_user_id(db, proyecto_id)
    )
    db.add(nuevo_archivo)
    db.commit()
    db.refresh(nuevo_archivo)
    file_service.save_archivo_contenido(db, nuevo_archivo.id, file_path)

    if nodo_id is not None:
        existing_wfs = db.query(Wireframe).filter(
            Wireframe.proyecto_id == proyecto_id,
            Wireframe.nodo_id == nodo_id
        ).all()
        for old_wf in existing_wfs:
            db.delete(old_wf)
        db.commit()

    new_wireframe = Wireframe(
        proyecto_id=proyecto_id,
        archivo_id=nuevo_archivo.id,
        nodo_id=nodo_id,
        version="v1",
        generado_por_ia=False
    )
    db.add(new_wireframe)
    db.commit()
    
    db.refresh(new_wireframe)
    
    # Generate default checklist items for wireframe (plain language for grayscale box sketches)
    default_items = [
        "¿Los recuadros y bloques principales se ven alineados y ordenados?",
        "¿Las cajas que cumplen funciones parecidas mantienen tamaños parecidos?",
        "¿Los espacios están bien repartidos sin zonas muy amontonadas ni vacías?",
        "¿La pantalla incluye solo las cajas necesarias para entender qué va en cada lugar?"
    ]
    
    for pregunta in default_items:
        chk = WireframeChecklistItem(
            wireframe_id=new_wireframe.id,
            pregunta=pregunta,
            origen="manual",
            estado="pendiente"
        )
        db.add(chk)
    db.commit()

    return new_wireframe


def get_wireframes(db: Session, proyecto_id: int):
    return db.query(Wireframe).filter(Wireframe.proyecto_id == proyecto_id).all()

def update_contenido_inventario(db: Session, item_id: int, item_data: ContenidoItemUpdate):
    item = db.query(ContenidoItem).filter(ContenidoItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item de inventario no encontrado")
    
    update_data = item_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(item, key, value)
    
    db.commit()
    db.refresh(item)
    return item

def delete_contenido_inventario(db: Session, item_id: int):
    item = db.query(ContenidoItem).filter(ContenidoItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item de inventario no encontrado")
    db.delete(item)
    db.commit()
    return {"message": "Item de inventario eliminado"}

# --- WIREFRAMES ADICIONAL ---

def update_wireframe(db: Session, wireframe_id: int, nodo_id: Optional[int] = None):
    wireframe = db.query(Wireframe).filter(Wireframe.id == wireframe_id).first()
    if not wireframe:
        raise HTTPException(status_code=404, detail="Wireframe no encontrado")
    wireframe.nodo_id = nodo_id
    db.commit()
    db.refresh(wireframe)
    return wireframe

def delete_wireframe(db: Session, wireframe_id: int):
    wireframe = db.query(Wireframe).filter(Wireframe.id == wireframe_id).first()
    if not wireframe:
        raise HTTPException(status_code=404, detail="Wireframe no encontrado")
    db.delete(wireframe)
    db.commit()
    return {"message": "Wireframe eliminado correctamente"}

# --- PHASE 2 CHECKLIST ---
from app.models.diseno_conceptual_model import DisenoConceptualChecklistItem
from app.schemas.diseno_conceptual_schema import (
    DisenoConceptualChecklistItemCreate, DisenoConceptualChecklistItemUpdate, WireframeChecklistItemUpdate, WireframeChecklistItemCreate
)

def get_project_checklist(db: Session, proyecto_id: int):
    items = db.query(DisenoConceptualChecklistItem).filter(DisenoConceptualChecklistItem.proyecto_id == proyecto_id).all()
    if not items:
        from app.models.investigation_model import ArquetipoUsuario, InvestigacionInforme
        from app.models.diseno_conceptual_model import OrigenChecklist, EstadoChecklist
        from app.core.config import settings
        import json
        
        arquetipos = db.query(ArquetipoUsuario).filter(ArquetipoUsuario.proyecto_id == proyecto_id).all()
        informe = db.query(InvestigacionInforme).filter(InvestigacionInforme.proyecto_id == proyecto_id).first()
        
        context = "Investigación de Fase 1:\n"
        if informe:
            context += f"- Problema: {informe.problema or 'N/A'}\n"
            context += f"- Objetivo: {informe.objetivo or 'N/A'}\n"
            context += f"- Producto: {informe.producto or 'N/A'}\n"
            context += f"- Expectativas: {informe.expectativas or 'N/A'}\n"
            context += f"- Situación actual / requerimientos: {informe.analisis_actual or 'N/A'}\n"
            context += f"- Restricciones: {informe.restricciones or 'N/A'}\n"
        
        context += "\nArquetipos de Usuario:\n"
        for arq in arquetipos:
            context += f"- {arq.nombre} ({arq.etiqueta}): "
            needs = [n.descripcion for n in arq.necesidades]
            context += ", ".join(needs) if needs else "Sin necesidades"
            context += "\n"

        from app.services.ai_client import generate_gemini_json, has_configured_api_keys

        checklist_list = []

        if not has_configured_api_keys():
            checklist_list = ["Error: Falta configurar GEMINI_API_KEY o GEMINI_API_KEYS en .env para usar la IA."]
        else:
            try:
                prompt = f'''Ayuda a una persona SIN conocimientos técnicos de diseño a revisar su primer boceto en papel o cajas grises usando la información de la Fase 1.

CONTEXTO IMPORTANTE:
- En esta etapa el usuario SOLO dibuja bocetos simples con cajas y recuadros grises para indicar dónde irá cada cosa. NO hay colores, NO hay tipografías reales, NO hay imágenes reales ni textos definitivos.
- El usuario NO sabe diseño UX/UI, así que debes hablarle en español cotidiano, muy claro y directo.

REGLAS OBLIGATORIAS:
1. LENGUAJE SIMPLE (CERO TECNICISMOS): Prohibido usar palabras como "wireframe", "baja fidelidad", "distribución espacial", "jerarquía visual", "arquitectura", "flujo de navegación", "CTA", "componentes funcionales" o medidas como "1440x900 px".
2. PREGUNTAS CORTAS: Máximo 15 palabras por pregunta, en forma de pregunta sencilla que se pueda responder con Sí o No.
3. ENFOQUE EN ESPACIOS Y CAJAS GRISES: Pregunta únicamente si el boceto dejó un espacio o recuadro reservado para cada parte importante pedida en la Fase 1.
   Ejemplos del tono exacto esperado:
   - "¿Tiene un espacio arriba para el buscador y el perfil?"
   - "¿Se dejó una barra al costado para las opciones del menú?"
   - "¿Hay recuadros reservados para mostrar las tarjetas de resumen?"
   - "¿Existe un bloque grande para mostrar la lista principal?"
   - "¿Se reservó espacio para el botón principal de acción?"
4. Genera entre 4 y 6 preguntas concretas adaptadas directamente al contexto del proyecto.

Devuelve ESTRICTAMENTE un array JSON de strings (ejemplo: ["¿Pregunta 1?", "¿Pregunta 2?"]).

Información del proyecto (Fase 1):
{context}'''

                checklist_list = generate_gemini_json(prompt=prompt, temperature=0.2)
            except Exception as e:
                print("Error llamando a Gemini:", e)
                # Fallback simple adaptado a bocetos con cajas grises
                checklist_list = [
                    "¿Se dejó un espacio claro para cada parte principal que pidió el proyecto?",
                    "¿Las cajas y recuadros dejan ver dónde irán los listados, buscadores o botones?",
                    "¿Se incluye un espacio visible para el menú o navegación principal?",
                    "¿El boceto muestra de forma sencilla dónde estará la información más importante?"
                ]
                
        created_any = False
        for desc in checklist_list:
            clean_desc = str(desc).strip()
            if not clean_desc:
                continue
            new_item = DisenoConceptualChecklistItem(
                proyecto_id=proyecto_id,
                pregunta=clean_desc,
                origen=OrigenChecklist.ia,
                estado=EstadoChecklist.pendiente
            )
            db.add(new_item)
            created_any = True
            
        if created_any:
            db.commit()
            items = db.query(DisenoConceptualChecklistItem).filter(DisenoConceptualChecklistItem.proyecto_id == proyecto_id).all()
            
    return items


def regenerate_project_checklist(db: Session, proyecto_id: int):
    db.query(DisenoConceptualChecklistItem).filter(DisenoConceptualChecklistItem.proyecto_id == proyecto_id).delete()
    db.commit()
    return get_project_checklist(db, proyecto_id)

def create_project_checklist_item(db: Session, proyecto_id: int, item_data: DisenoConceptualChecklistItemCreate):
    new_item = DisenoConceptualChecklistItem(
        proyecto_id=proyecto_id,
        pregunta=item_data.pregunta,
        origen=item_data.origen,
        estado=item_data.estado
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    return new_item

def update_project_checklist_item(db: Session, item_id: int, item_data: DisenoConceptualChecklistItemUpdate):
    item = db.query(DisenoConceptualChecklistItem).filter(DisenoConceptualChecklistItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item no encontrado")
    
    update_data = item_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(item, key, value)
        
    db.commit()
    db.refresh(item)
    return item

def delete_project_checklist_item(db: Session, item_id: int):
    item = db.query(DisenoConceptualChecklistItem).filter(DisenoConceptualChecklistItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item no encontrado")
    db.delete(item)
    db.commit()
    return {"message": "Item eliminado"}

# --- WIREFRAME CHECKLIST ---
def get_wireframe_checklist(db: Session, wireframe_id: int):
    return db.query(WireframeChecklistItem).filter(WireframeChecklistItem.wireframe_id == wireframe_id).all()

def create_wireframe_checklist_item(db: Session, wireframe_id: int, item_data: WireframeChecklistItemCreate):
    new_item = WireframeChecklistItem(
        wireframe_id=wireframe_id,
        pregunta=item_data.pregunta,
        origen=item_data.origen,
        estado=item_data.estado
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    return new_item

def update_wireframe_checklist_item(db: Session, item_id: int, item_data: WireframeChecklistItemUpdate):
    item = db.query(WireframeChecklistItem).filter(WireframeChecklistItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item no encontrado")
    
    update_data = item_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(item, key, value)
        
    db.commit()
    db.refresh(item)
    return item

def delete_wireframe_checklist_item(db: Session, item_id: int):
    item = db.query(WireframeChecklistItem).filter(WireframeChecklistItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item no encontrado")
    db.delete(item)
    db.commit()
    return {"message": "Item eliminado"}


# --- PERSISTENCIA DE EVALUACIONES AUTOMÁTICAS Y MÓDULOS PERSONALIZADOS (FASE 2) ---
def save_wireframe_evaluation(db: Session, wireframe_id: int, field_name: str, result_payload: dict):
    """Guarda en base de datos el resultado de evaluación (ngo_result, multicriteria_result o restructuring_result)."""
    evaluacion = db.query(WireframeEvaluacion).filter(WireframeEvaluacion.wireframe_id == wireframe_id).first()
    if not evaluacion:
        evaluacion = WireframeEvaluacion(wireframe_id=wireframe_id)
        db.add(evaluacion)
    setattr(evaluacion, field_name, result_payload)
    db.commit()
    db.refresh(evaluacion)
    return evaluacion


def get_custom_modules(db: Session, proyecto_id: int):
    config = db.query(DisenoConceptualConfig).filter(DisenoConceptualConfig.proyecto_id == proyecto_id).first()
    return config.custom_modules if (config and config.custom_modules) else []


def save_custom_modules(db: Session, proyecto_id: int, modules: list):
    clean_modules = []
    seen = set()
    for mod in modules or []:
        text_val = str(mod).strip()
        if text_val and text_val not in seen:
            seen.add(text_val)
            clean_modules.append(text_val)

    config = db.query(DisenoConceptualConfig).filter(DisenoConceptualConfig.proyecto_id == proyecto_id).first()
    if not config:
        config = DisenoConceptualConfig(proyecto_id=proyecto_id, custom_modules=clean_modules)
        db.add(config)
    else:
        config.custom_modules = clean_modules
    db.commit()
    db.refresh(config)
    return config.custom_modules or []




import os
import uuid
import shutil
from typing import Optional
from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session
from app.models.file_model import Archivo, ArchivoContenido

UPLOAD_DIR = "uploads"

# Asegurar que el directorio exista
os.makedirs(UPLOAD_DIR, exist_ok=True)


def resolve_uploader_user_id(db: Session, proyecto_id: int) -> int:
    """Resuelve un user_id válido para Archivo.subido_por usando dueño del proyecto o primer usuario."""
    from app.models.project_model import Proyecto
    from app.models.user_model import User

    proyecto = db.query(Proyecto).filter(Proyecto.id == proyecto_id).first()
    if proyecto and getattr(proyecto, "creado_por", None):
        return int(proyecto.creado_por)
    first_user = db.query(User.id).order_by(User.id.asc()).first()
    if first_user:
        return int(first_user[0])
    return 1


def save_archivo_contenido(db: Session, archivo_id: int, file_path: str) -> None:
    """Guarda el contenido binario del archivo en archivo_contenidos como respaldo persistente."""
    try:
        if not os.path.exists(file_path):
            return
        with open(file_path, "rb") as f:
            data = f.read()
        existing = db.query(ArchivoContenido).filter(ArchivoContenido.archivo_id == archivo_id).first()
        if existing:
            existing.contenido = data
        else:
            db.add(ArchivoContenido(archivo_id=archivo_id, contenido=data))
        db.commit()
    except Exception:
        db.rollback()


def ensure_archivo_on_disk(db: Session, archivo: Optional[Archivo]) -> Optional[str]:
    """Verifica que el archivo exista en disco; si fue borrado (redeploy/reinicio), lo restaura desde BD."""
    if not archivo or not getattr(archivo, "ruta_almacenamiento", None):
        return None
    target_path = archivo.ruta_almacenamiento
    if not os.path.isabs(target_path):
        target_path = os.path.join(os.getcwd(), target_path)

    if os.path.exists(target_path):
        return target_path

    stored = db.query(ArchivoContenido).filter(ArchivoContenido.archivo_id == archivo.id).first()
    if not stored or stored.contenido is None:
        return None

    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    with open(target_path, "wb") as f:
        f.write(stored.contenido)
    return target_path


def restore_upload_file_by_rel_path(db: Session, rel_path: str) -> Optional[str]:
    """Restaura un archivo bajo /uploads/<rel_path> desde ArchivoContenido si no está en disco."""
    norm_rel = "uploads/" + rel_path.replace("\\", "/").lstrip("/")
    disk_path = os.path.join(os.getcwd(), norm_rel)
    if os.path.exists(disk_path):
        return disk_path

    basename = os.path.basename(norm_rel)
    candidates = db.query(Archivo).filter(Archivo.ruta_almacenamiento.ilike(f"%{basename}")).all()
    for arch in candidates:
        stored_norm = (arch.ruta_almacenamiento or "").replace("\\", "/").lstrip("./")
        if stored_norm == norm_rel or os.path.basename(stored_norm) == basename:
            restored = ensure_archivo_on_disk(db, arch)
            if restored and os.path.exists(restored):
                return restored
    return None


def upload_file(
    db: Session,
    file: UploadFile,
    proyecto_id: int,
    subido_por: int,
    fase_id: int = None,
    contexto_tipo: str = None,
    contexto_id: int = None
):
    try:
        file_ext = os.path.splitext(file.filename)[1]
        unique_filename = f"{uuid.uuid4().hex}{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        file_size = os.path.getsize(file_path)

        new_file = Archivo(
            proyecto_id=proyecto_id,
            fase_id=fase_id,
            contexto_tipo=contexto_tipo,
            contexto_id=contexto_id,
            nombre_original=file.filename,
            ruta_almacenamiento=file_path,
            mime_type=file.content_type,
            tamano_bytes=file_size,
            subido_por=subido_por
        )

        db.add(new_file)
        db.commit()
        db.refresh(new_file)

        save_archivo_contenido(db, new_file.id, file_path)

        return new_file
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error al subir archivo: {str(e)}")


def get_files_by_phase(db: Session, proyecto_id: int, fase_id: int, contexto_tipo: str = None):
    query = db.query(Archivo).filter(
        Archivo.proyecto_id == proyecto_id,
        Archivo.fase_id == fase_id
    )
    if contexto_tipo:
        query = query.filter(Archivo.contexto_tipo == contexto_tipo)
    return query.all()


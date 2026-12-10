import os
import logging

# Silenciar avisos informativos/warnings nativos de TensorFlow antes de su carga
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
logging.getLogger("tensorflow").setLevel(logging.ERROR)

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from app.routers import user_router, auth_router, investigation_router, project_router, diseno_conceptual_router, diseno_detallado_router, diseno_detallado_pantallas_router, diseno_visual_router, client_router, assessment_router
from app.core.database import engine, Base, get_db
from app.models import user_model, client_model, project_model, file_model, investigation_model, diseno_conceptual_model, diseno_visual_model, diseno_detallado_model, assessment_model

# Crear las tablas en la base de datos automáticamente al iniciar
Base.metadata.create_all(bind=engine)


def ensure_typography_columns():
    """Agrega de forma idempotente letter_spacing y line_height_px si la tabla ya existia."""
    inspector = inspect(engine)
    if "diseno_visual_tipografias" not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns("diseno_visual_tipografias")}
    with engine.begin() as conn:
        if "letter_spacing" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_tipografias ADD COLUMN letter_spacing FLOAT NULL"))
        if "line_height_px" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_tipografias ADD COLUMN line_height_px INT NULL"))


def ensure_config_columns():
    """Agrega de forma idempotente las columnas de metadatos tipograficos en diseno_visual_config."""
    inspector = inspect(engine)
    if "diseno_visual_config" not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns("diseno_visual_config")}
    with engine.begin() as conn:
        if "escala_base" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_config ADD COLUMN escala_base INT DEFAULT 16"))
        if "escala_ratio" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_config ADD COLUMN escala_ratio FLOAT DEFAULT 1.25"))
        if "baseline_grid_step" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_config ADD COLUMN baseline_grid_step INT DEFAULT 4"))
        if "arquetipo" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_config ADD COLUMN arquetipo VARCHAR(50) DEFAULT 'saas'"))
        if "pasos_completados" not in existing_cols:
            conn.execute(text("ALTER TABLE diseno_visual_config ADD COLUMN pasos_completados JSON NULL"))


def ensure_nodos_pantalla_columns():
    """Amplia de forma idempotente nombre y descripcion en nodos_pantalla para aceptar textos extensos."""
    inspector = inspect(engine)
    if "nodos_pantalla" not in inspector.get_table_names():
        return
    cols = {col["name"]: col for col in inspector.get_columns("nodos_pantalla")}
    with engine.begin() as conn:
        desc_col = cols.get("descripcion")
        if desc_col and getattr(desc_col.get("type"), "length", None) is not None:
            conn.execute(text("ALTER TABLE nodos_pantalla MODIFY COLUMN descripcion TEXT NULL"))
        nom_col = cols.get("nombre")
        nom_len = getattr(nom_col.get("type"), "length", None) if nom_col else None
        if nom_len is not None and nom_len < 255:
            conn.execute(text("ALTER TABLE nodos_pantalla MODIFY COLUMN nombre VARCHAR(255) NOT NULL"))


def ensure_checklist_columns():
    """Amplia de forma idempotente pregunta en checklists de Fase 2 para evitar recortes."""
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    for table in ("wireframe_checklist_items", "diseno_conceptual_checklist_items"):
        if table not in table_names:
            continue
        cols = {col["name"]: col for col in inspector.get_columns(table)}
        preg_col = cols.get("pregunta")
        if preg_col and getattr(preg_col.get("type"), "length", None) is not None:
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table} MODIFY COLUMN pregunta TEXT NOT NULL"))


def ensure_user_email_nullable():
    """Permite NULL en users.email de forma idempotente para registros sin correo."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    cols = {col["name"]: col for col in inspector.get_columns("users")}
    email_col = cols.get("email")
    if email_col and not email_col.get("nullable", True):
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE users MODIFY COLUMN email VARCHAR(100) NULL"))


def ensure_cliente_user_id_column():
    """Agrega user_id a clientes de forma idempotente para aislar clientes por usuario."""
    inspector = inspect(engine)
    if "clientes" not in inspector.get_table_names():
        return
    cols = {col["name"] for col in inspector.get_columns("clientes")}
    if "user_id" not in cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE clientes ADD COLUMN user_id INT NULL"))
            conn.execute(text("CREATE INDEX ix_clientes_user_id ON clientes (user_id)"))
            conn.execute(
                text(
                    "ALTER TABLE clientes ADD CONSTRAINT fk_clientes_user "
                    "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                )
            )


ensure_typography_columns()
ensure_config_columns()
ensure_nodos_pantalla_columns()
ensure_checklist_columns()
ensure_user_email_nullable()
ensure_cliente_user_id_column()

app = FastAPI(title="API STYLE")

# CORS config: permite localhost y cualquier dispositivo en la red local (WiFi)
origins = [
    "http://localhost:4200",
    "http://localhost:8080",
    "http://localhost:3000",
]

from fastapi.staticfiles import StaticFiles

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"^https?://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded files con respaldo automático desde BD si el almacenamiento local se reinició
os.makedirs("uploads", exist_ok=True)


@app.get("/uploads/{file_path:path}")
def serve_uploaded_file(file_path: str, db: Session = Depends(get_db)):
    from app.services.file_service import restore_upload_file_by_rel_path

    uploads_root = os.path.abspath("uploads")
    requested_abs = os.path.abspath(os.path.join(uploads_root, file_path))
    if not requested_abs.startswith(uploads_root):
        raise HTTPException(status_code=400, detail="Ruta inválida")

    if os.path.isfile(requested_abs):
        return FileResponse(requested_abs)

    restored_path = restore_upload_file_by_rel_path(db, file_path)
    if restored_path and os.path.isfile(restored_path):
        return FileResponse(restored_path)

    raise HTTPException(status_code=404, detail="Archivo no encontrado")


app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

app.include_router(auth_router.router)
app.include_router(user_router.router)
app.include_router(investigation_router.router)
app.include_router(project_router.router)
app.include_router(diseno_conceptual_router.router)
app.include_router(diseno_visual_router.router)
app.include_router(diseno_detallado_router.router)
app.include_router(diseno_detallado_pantallas_router.router)
app.include_router(client_router.router)
app.include_router(assessment_router.router)
app.include_router(assessment_router.public_router)


@app.get("/")
def read_root():
    return {"status": "ok", "message": "Conexión exitosa desde el backend FastAPI"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

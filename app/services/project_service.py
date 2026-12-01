from sqlalchemy.orm import Session
from typing import Optional
from app.models.project_model import Proyecto
from app.models.client_model import Cliente
from app.schemas.project_schema import ProyectoCreate, ProyectoUpdate
from fastapi import HTTPException

def _resolve_client(db: Session, client_id: Optional[int], client_name: Optional[str]) -> Optional[int]:
    if client_name is not None:
        trimmed = client_name.strip()
        if not trimmed:
            return None
        existing = db.query(Cliente).filter(Cliente.nombre == trimmed).first()
        if existing:
            return existing.id
        new_client = Cliente(nombre=trimmed)
        db.add(new_client)
        db.commit()
        db.refresh(new_client)
        return new_client.id
    return client_id

def get_projects(db: Session, user_id: int, skip: int = 0, limit: int = 100):
    return db.query(Proyecto).filter(Proyecto.user_id == user_id).offset(skip).limit(limit).all()

def get_project_by_id(db: Session, project_id: int, user_id: int):
    project = db.query(Proyecto).filter(Proyecto.id == project_id, Proyecto.user_id == user_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return project

def create_project(db: Session, project_in: ProyectoCreate, user_id: int):
    # Asignamos el user_id autenticado al nuevo proyecto
    new_project_data = project_in.model_dump()
    new_project_data["user_id"] = user_id
    
    cliente_nombre = new_project_data.pop("cliente_nombre", None)
    if cliente_nombre is not None:
        new_project_data["cliente_id"] = _resolve_client(db, new_project_data.get("cliente_id"), cliente_nombre)
    
    new_project = Proyecto(**new_project_data)
    
    db.add(new_project)
    db.commit()
    db.refresh(new_project)
    return new_project

def update_project(db: Session, project_id: int, project_in: ProyectoUpdate, user_id: int):
    # Validamos pertenencia
    project = get_project_by_id(db, project_id, user_id)
    update_data = project_in.model_dump(exclude_unset=True)
    
    # Prevenimos que se cambie el responsable por error o de manera maliciosa
    if "user_id" in update_data:
        del update_data["user_id"]
        
    if "cliente_nombre" in update_data:
        cliente_nombre = update_data.pop("cliente_nombre")
        update_data["cliente_id"] = _resolve_client(db, update_data.get("cliente_id"), cliente_nombre)
        
    for key, value in update_data.items():
        setattr(project, key, value)
        
    db.add(project)
    db.commit()
    db.refresh(project)
    return project

def delete_project(db: Session, project_id: int, user_id: int):
    # Validamos pertenencia
    project = get_project_by_id(db, project_id, user_id)
    db.delete(project)
    db.commit()
    return {"message": "Proyecto eliminado exitosamente"}

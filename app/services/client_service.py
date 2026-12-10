from typing import Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.client_model import Cliente
from app.schemas.client_schema import ClienteCreate


def get_clients(db: Session, user_id: int, skip: int = 0, limit: int = 100):
    """Lista únicamente los clientes pertenecientes al usuario autenticado."""
    return (
        db.query(Cliente)
        .filter(Cliente.user_id == user_id)
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_client_by_id(db: Session, client_id: int, user_id: int) -> Optional[Cliente]:
    """Obtiene un cliente por id validando que pertenezca al usuario."""
    return (
        db.query(Cliente)
        .filter(Cliente.id == client_id, Cliente.user_id == user_id)
        .first()
    )


def create_client(db: Session, client: ClienteCreate, user_id: int):
    """Crea un cliente asociado al usuario autenticado."""
    db_client = Cliente(
        nombre=client.nombre,
        contacto_nombre=client.contacto_nombre,
        contacto_correo=client.contacto_correo,
        user_id=user_id,
    )
    db.add(db_client)
    db.commit()
    db.refresh(db_client)
    return db_client


def resolve_client_for_user(
    db: Session,
    client_id: Optional[int],
    client_name: Optional[str],
    user_id: int,
) -> Optional[int]:
    """Resuelve o crea un cliente para el usuario, validando pertenencia."""
    if client_name is not None:
        trimmed = client_name.strip()
        if not trimmed:
            return None
        existing = (
            db.query(Cliente)
            .filter(Cliente.nombre == trimmed, Cliente.user_id == user_id)
            .first()
        )
        if existing:
            return existing.id
        new_client = Cliente(nombre=trimmed, user_id=user_id)
        db.add(new_client)
        db.commit()
        db.refresh(new_client)
        return new_client.id

    if client_id is not None:
        owned_client = get_client_by_id(db, client_id=client_id, user_id=user_id)
        if not owned_client:
            raise HTTPException(status_code=404, detail="Cliente no encontrado")
        return owned_client.id

    return None

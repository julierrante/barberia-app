
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Barberia, Service


class ServicioError(Exception):
    """Error de validación de un servicio."""
    pass


def crear_servicio(
    db: Session,
    *,
    barberia_id: int,
    nombre: str,
    duracion_minutos: int,
    precio_centavos: int,
    sena_centavos: int = 0,
    descripcion: str | None = None,
) -> Service:
    nombre = nombre.strip()
    descripcion = descripcion.strip() if descripcion else None

    if not nombre or len(nombre) > 120:
        raise ServicioError(
            "El nombre del servicio debe tener entre 1 y 120 caracteres."
        )

    if duracion_minutos <= 0:
        raise ServicioError(
            "La duración debe ser mayor a cero."
        )

    if precio_centavos < 0:
        raise ServicioError(
            "El precio no puede ser negativo."
        )

    if sena_centavos < 0 or sena_centavos > precio_centavos:
        raise ServicioError(
            "La seña debe estar entre cero y el precio total."
        )

    barberia = db.scalar(
        select(Barberia).where(
            Barberia.id == barberia_id,
            Barberia.activa.is_(True),
        )
    )

    if barberia is None:
        raise ServicioError(
            "La barbería no existe o está inactiva."
        )

    servicio = Service(
        barberia_id=barberia.id,
        name=nombre,
        description=descripcion,
        duration_minutes=duracion_minutos,
        price_cents=precio_centavos,
        deposit_cents=sena_centavos,
        active=True,
    )

    db.add(servicio)
    db.commit()
    db.refresh(servicio)

    return servicio


def editar_servicio(
    db: Session,
    *,
    barberia_id: int,
    servicio_id: int,
    nombre: str,
    duracion_minutos: int,
    precio_centavos: int,
    sena_centavos: int = 0,
    descripcion: str | None = None,
) -> Service:
    nombre = nombre.strip()
    descripcion = descripcion.strip() if descripcion else None

    if not nombre or len(nombre) > 120:
        raise ServicioError(
            "El nombre del servicio debe tener entre 1 y 120 caracteres."
        )

    if duracion_minutos <= 0:
        raise ServicioError(
            "La duración debe ser mayor a cero."
        )

    if precio_centavos < 0:
        raise ServicioError(
            "El precio no puede ser negativo."
        )

    if sena_centavos < 0 or sena_centavos > precio_centavos:
        raise ServicioError(
            "La seña debe estar entre cero y el precio total."
        )

    servicio = db.scalar(
        select(Service).where(
            Service.id == servicio_id,
            Service.barberia_id == barberia_id,
        )
    )

    if servicio is None:
        raise ServicioError(
            "El servicio no existe o no pertenece a esta barbería."
        )

    servicio.name = nombre
    servicio.description = descripcion
    servicio.duration_minutes = duracion_minutos
    servicio.price_cents = precio_centavos
    servicio.deposit_cents = sena_centavos

    db.commit()
    db.refresh(servicio)

    return servicio


def cambiar_estado_servicio(
    db: Session,
    *,
    barberia_id: int,
    servicio_id: int,
    activo: bool,
) -> Service:
    servicio = db.scalar(
        select(Service).where(
            Service.id == servicio_id,
            Service.barberia_id == barberia_id,
        )
    )

    if servicio is None:
        raise ServicioError(
            "El servicio no existe o no pertenece a esta barbería."
        )

    servicio.active = activo

    db.commit()
    db.refresh(servicio)

    return servicio

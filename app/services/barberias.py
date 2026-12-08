
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import hash_password, normalize_email
from app.models import Barberia, OwnerAccount
from app.services.barbers import slugify


SLUGS_RESERVADOS = {
    "admin",
    "api",
    "www",
    "app",
    "mail",
    "static",
    "assets",
    "soporte",
    "support",
}


class BarberiaRegistrationError(Exception):
    pass


def crear_barberia(
    db: Session,
    *,
    nombre: str,
    email_propietario: str,
    password: str,
) -> Barberia:
    nombre = nombre.strip()
    email = normalize_email(email_propietario)

    # Validar nombre de la barbería.
    if not nombre or len(nombre) > 120:
        raise BarberiaRegistrationError(
            "El nombre de la barbería debe tener entre 1 y 120 caracteres."
        )

    # Validar email del propietario.
    if not email or len(email) > 160 or "@" not in email:
        raise BarberiaRegistrationError(
            "Ingresá un email válido para el propietario."
        )

    # Validar contraseña.
    if len(password) < 8:
        raise BarberiaRegistrationError(
            "La contraseña debe tener al menos 8 caracteres."
        )

    # Generar el identificador para el subdominio.
    slug = slugify(nombre)

    # Evitar nombres formados únicamente por símbolos.
    if not any(caracter.isalnum() for caracter in nombre):
        raise BarberiaRegistrationError(
            "El nombre debe contener letras o números."
        )

    # Evitar subdominios reservados para la plataforma.
    if slug in SLUGS_RESERVADOS:
        raise BarberiaRegistrationError(
            "Ese identificador está reservado para el sistema."
        )

    # Una etiqueta DNS no puede superar los 63 caracteres.
    if len(slug) > 63:
        raise BarberiaRegistrationError(
            "El identificador de la barbería es demasiado largo."
        )

    # Verificar que no exista otra barbería con el mismo slug.
    if db.scalar(
        select(Barberia.id).where(Barberia.slug == slug)
    ) is not None:
        raise BarberiaRegistrationError(
            "Ya existe una barbería con ese identificador."
        )

    # Verificar que el email del propietario no esté registrado.
    if db.scalar(
        select(OwnerAccount.id).where(OwnerAccount.email == email)
    ) is not None:
        raise BarberiaRegistrationError(
            "Ya existe un propietario con ese email."
        )

    # Crear barbería.
    barberia = Barberia(
        nombre=nombre,
        slug=slug,
        activa=True,
    )

    # Crear propietario vinculado a esa barbería.
    propietario = OwnerAccount(
        barberia=barberia,
        email=email,
        password_hash=hash_password(password),
    )

    db.add_all([barberia, propietario])

    # Guardar ambos registros en una única transacción.
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise BarberiaRegistrationError(
            "No se pudo registrar la barbería. Revisá los datos."
        ) from None

    db.refresh(barberia)

    return barberia


"""Pruebas del registro de nuevas barberías y propietarios."""

from sqlalchemy import select

from app.auth import verify_password
from app.models import Barberia, OwnerAccount
from app.services.barberias import crear_barberia
import pytest
from app.services.barberias import BarberiaRegistrationError
from unittest.mock import patch
from sqlalchemy.exc import IntegrityError
from fastapi.testclient import TestClient
from app.main import app
from scripts import crear_barberia as comando_barberia


def test_crear_barberia_con_propietario(db):
    barberia = crear_barberia(
        db,
        nombre="Barbería Oeste",
        email_propietario="oeste@test.com",
        password="clave-segura-123",
    )

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.barberia_id == barberia.id
        )
    )

    try:
        assert barberia.nombre == "Barbería Oeste"
        assert barberia.slug == "barberia-oeste"
        assert barberia.activa is True

        assert propietario is not None
        assert propietario.email == "oeste@test.com"
        assert propietario.password_hash != "clave-segura-123"
        assert verify_password(
            "clave-segura-123",
            propietario.password_hash,
        )

    finally:
        if propietario is not None:
            db.delete(propietario)
            db.flush()

        db.delete(barberia)
        db.commit()


def test_no_permite_registrar_barberia_duplicada(db):
    barberia = crear_barberia(
        db,
        nombre="Barbería Oeste",
        email_propietario="oeste@test.com",
        password="clave-segura-123",
    )

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.barberia_id == barberia.id
        )
    )

    try:
        with pytest.raises(BarberiaRegistrationError):
            crear_barberia(
                db,
                nombre="Barbería Oeste",
                email_propietario="otro@test.com",
                password="otra-clave-123",
            )

        barberias = db.scalars(
            select(Barberia).where(
                Barberia.slug == "barberia-oeste"
            )
        ).all()

        assert len(barberias) == 1

    finally:
        if propietario is not None:
            db.delete(propietario)
            db.flush()

        db.delete(barberia)
        db.commit()


def test_no_permite_email_de_propietario_duplicado(db):
    barberia = crear_barberia(
        db,
        nombre="Barbería Oeste",
        email_propietario="oeste@test.com",
        password="clave-segura-123",
    )

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.barberia_id == barberia.id
        )
    )

    try:
        with pytest.raises(BarberiaRegistrationError):
            crear_barberia(
                db,
                nombre="Barbería Este",
                email_propietario="OESTE@TEST.COM",
                password="otra-clave-123",
            )

        # La segunda barbería no debe haberse creado.
        barberia_este = db.scalar(
            select(Barberia).where(
                Barberia.slug == "barberia-este"
            )
        )

        assert barberia_este is None

        # El propietario original debe conservar su cuenta.
        assert db.scalar(
            select(OwnerAccount).where(
                OwnerAccount.email == "oeste@test.com"
            )
        ) is not None

    finally:
        if propietario is not None:
            db.delete(propietario)
            db.flush()

        db.delete(barberia)
        db.commit()


def test_error_al_guardar_no_deja_barberia_huerfana(db):
    # Simulamos un error de integridad al guardar.
    with patch.object(db, "commit", side_effect=IntegrityError(
        "INSERT",
        {},
        Exception("Error simulado"),
    )):
        with pytest.raises(BarberiaRegistrationError):
            crear_barberia(
                db,
                nombre="Barbería Fallida",
                email_propietario="fallida@test.com",
                password="clave-segura-123",
            )

    # Verificamos con una consulta nueva.
    barberia = db.scalar(
        select(Barberia).where(
            Barberia.slug == "barberia-fallida"
        )
    )

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.email == "fallida@test.com"
        )
    )

    assert barberia is None
    assert propietario is None


def test_propietario_nuevo_puede_iniciar_sesion(db):
    barberia = crear_barberia(
        db,
        nombre="Barbería Oeste",
        email_propietario="oeste-login@test.com",
        password="clave-segura-123",
    )

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.barberia_id == barberia.id
        )
    )

    try:
        with TestClient(
            app,
            base_url="http://barberia-oeste.tuapp.com",
        ) as client:
            response = client.post(
                "/admin/login",
                data={
                    "username": "oeste-login@test.com",
                    "password": "clave-segura-123",
                },
                follow_redirects=False,
            )

            assert response.status_code == 303
            assert response.headers["location"] == "/admin"

            panel = client.get("/admin")
            assert panel.status_code == 200

    finally:
        if propietario is not None:
            db.delete(propietario)
            db.flush()

        db.delete(barberia)
        db.commit()


def test_comando_administrativo_crea_barberia(
    db,
    monkeypatch,
):
    respuestas = iter([
        "Barbería Central",
        "central@test.com",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda mensaje: next(respuestas),
    )

    claves = iter([
        "clave-segura-123",
        "clave-segura-123",
    ])

    monkeypatch.setattr(
        comando_barberia,
        "getpass",
        lambda mensaje: next(claves),
    )

    resultado = comando_barberia.main()

    barberia = db.scalar(
        select(Barberia).where(
            Barberia.slug == "barberia-central"
        )
    )

    assert resultado == 0
    assert barberia is not None

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.barberia_id == barberia.id
        )
    )

    try:
        assert propietario is not None
        assert propietario.email == "central@test.com"
        assert verify_password(
            "clave-segura-123",
            propietario.password_hash,
        )
    finally:
        if propietario is not None:
            db.delete(propietario)
            db.flush()

        if barberia is not None:
            db.delete(barberia)

        db.commit()


@pytest.mark.parametrize(
    "nombre",
    [
        "Admin",
        "API",
        "WWW",
        "App",
        "Support",
        "!!!",
    ],
)
def test_no_permite_slugs_reservados_o_invalidos(db, nombre):
    with pytest.raises(BarberiaRegistrationError):
        crear_barberia(
            db,
            nombre=nombre,
            email_propietario="reservado@test.com",
            password="clave-segura-123",
        )

    propietario = db.scalar(
        select(OwnerAccount).where(
            OwnerAccount.email == "reservado@test.com"
        )
    )

    assert propietario is None

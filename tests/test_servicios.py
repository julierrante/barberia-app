
"""Pruebas de servicios independientes por barbería."""

import pytest
from sqlalchemy import select

from app.models import Barberia, Service
from app.services.servicios import (
    ServicioError,
    cambiar_estado_servicio,
    crear_servicio,
    editar_servicio,
)


def test_dos_barberias_tienen_precios_independientes(
    db,
    barberia_sur,
):
    # Obtener una barbería distinta de Sur.
    barberia_norte = db.scalar(
        select(Barberia).where(
            Barberia.id != barberia_sur.id,
            Barberia.activa.is_(True),
        )
    )

    assert barberia_norte is not None

    servicio_norte = crear_servicio(
        db,
        barberia_id=barberia_norte.id,
        nombre="Corte clásico",
        duracion_minutos=30,
        precio_centavos=1500000,
    )

    servicio_sur = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte clásico",
        duracion_minutos=45,
        precio_centavos=2000000,
    )

    try:
        assert servicio_norte.barberia_id != servicio_sur.barberia_id
        assert servicio_norte.name == servicio_sur.name
        assert servicio_norte.price_cents == 1500000
        assert servicio_sur.price_cents == 2000000
        assert servicio_norte.duration_minutes == 30
        assert servicio_sur.duration_minutes == 45

        # Verificar que cada barbería tenga su propio servicio.
        servicios_norte = db.scalars(
            select(Service).where(
                Service.barberia_id == barberia_norte.id,
                Service.id == servicio_norte.id,
            )
        ).all()

        servicios_sur = db.scalars(
            select(Service).where(
                Service.barberia_id == barberia_sur.id,
                Service.id == servicio_sur.id,
            )
        ).all()

        assert len(servicios_norte) == 1
        assert len(servicios_sur) == 1

    finally:
        db.delete(servicio_norte)
        db.delete(servicio_sur)
        db.commit()


@pytest.mark.parametrize(
    "nombre,duracion,precio,sena",
    [
        ("", 30, 1500000, 0),
        ("Corte clásico", 0, 1500000, 0),
        ("Corte clásico", -15, 1500000, 0),
        ("Corte clásico", 30, -100, 0),
        ("Corte clásico", 30, 1500000, -100),
        ("Corte clásico", 30, 1500000, 2000000),
    ],
)
def test_no_permite_servicios_con_datos_invalidos(
    db,
    barberia_sur,
    nombre,
    duracion,
    precio,
    sena,
):
    with pytest.raises(ServicioError):
        crear_servicio(
            db,
            barberia_id=barberia_sur.id,
            nombre=nombre,
            duracion_minutos=duracion,
            precio_centavos=precio,
            sena_centavos=sena,
        )

    # No debe haberse creado ningún servicio en Barbería Sur.
    servicios = db.scalars(
        select(Service).where(
            Service.barberia_id == barberia_sur.id
        )
    ).all()

    assert servicios == []


def test_no_permite_editar_servicio_de_otra_barberia(
    db,
    barberia_sur,
):
    barberia_norte = db.scalar(
        select(Barberia).where(
            Barberia.id != barberia_sur.id,
            Barberia.activa.is_(True),
        )
    )

    assert barberia_norte is not None

    servicio_sur = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte premium",
        duracion_minutos=45,
        precio_centavos=2000000,
    )

    try:
        with pytest.raises(ServicioError):
            editar_servicio(
                db,
                barberia_id=barberia_norte.id,
                servicio_id=servicio_sur.id,
                nombre="Corte modificado",
                duracion_minutos=15,
                precio_centavos=100,
            )

        db.refresh(servicio_sur)

        assert servicio_sur.name == "Corte premium"
        assert servicio_sur.price_cents == 2000000
        assert servicio_sur.duration_minutes == 45
        assert servicio_sur.barberia_id == barberia_sur.id

    finally:
        db.delete(servicio_sur)
        db.commit()


def test_permite_editar_servicio_de_su_barberia(
    db,
    barberia_sur,
):
    servicio = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte clásico",
        duracion_minutos=30,
        precio_centavos=1500000,
        sena_centavos=500000,
    )

    try:
        servicio_editado = editar_servicio(
            db,
            barberia_id=barberia_sur.id,
            servicio_id=servicio.id,
            nombre="Corte premium",
            duracion_minutos=45,
            precio_centavos=2000000,
            sena_centavos=700000,
            descripcion="Corte con lavado incluido",
        )

        assert servicio_editado.id == servicio.id
        assert servicio_editado.name == "Corte premium"
        assert servicio_editado.duration_minutes == 45
        assert servicio_editado.price_cents == 2000000
        assert servicio_editado.deposit_cents == 700000
        assert servicio_editado.description == "Corte con lavado incluido"
        assert servicio_editado.barberia_id == barberia_sur.id

        # Comprobar que los cambios quedaron guardados.
        db.refresh(servicio)
        assert servicio.price_cents == 2000000

    finally:
        db.delete(servicio)
        db.commit()


def test_permite_desactivar_y_reactivar_servicio_propio(
    db,
    barberia_sur,
):
    servicio = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte premium",
        duracion_minutos=45,
        precio_centavos=2000000,
    )

    try:
        assert servicio.active is True

        # Desactivar el servicio.
        servicio_desactivado = cambiar_estado_servicio(
            db,
            barberia_id=barberia_sur.id,
            servicio_id=servicio.id,
            activo=False,
        )

        assert servicio_desactivado.active is False

        # Reactivar el mismo servicio.
        servicio_reactivado = cambiar_estado_servicio(
            db,
            barberia_id=barberia_sur.id,
            servicio_id=servicio.id,
            activo=True,
        )

        assert servicio_reactivado.active is True

        # El registro sigue existiendo.
        db.refresh(servicio)
        assert servicio.active is True

    finally:
        db.delete(servicio)
        db.commit()


def test_no_permite_cambiar_estado_de_servicio_ajeno(
    db,
    barberia_sur,
):
    barberia_norte = db.scalar(
        select(Barberia).where(
            Barberia.id != barberia_sur.id,
            Barberia.activa.is_(True),
        )
    )

    assert barberia_norte is not None

    servicio_sur = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte exclusivo",
        duracion_minutos=40,
        precio_centavos=1800000,
    )

    try:
        with pytest.raises(ServicioError):
            cambiar_estado_servicio(
                db,
                barberia_id=barberia_norte.id,
                servicio_id=servicio_sur.id,
                activo=False,
            )

        # El servicio de Sur continúa activo.
        db.refresh(servicio_sur)

        assert servicio_sur.active is True
        assert servicio_sur.barberia_id == barberia_sur.id

    finally:
        db.delete(servicio_sur)
        db.commit()


def test_panel_servicios_aislado_por_barberia(
    db,
    barberia_sur,
    admin_client,
    admin_client_sur,
):
    # Obtener la barbería correspondiente al cliente de Norte.
    barberia_norte = db.scalar(
        select(Barberia).where(
            Barberia.id != barberia_sur.id,
            Barberia.activa.is_(True),
        )
    )

    assert barberia_norte is not None

    servicio_norte = crear_servicio(
        db,
        barberia_id=barberia_norte.id,
        nombre="Servicio Exclusivo Norte Test",
        duracion_minutos=30,
        precio_centavos=1500000,
    )

    servicio_sur = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Servicio Exclusivo Sur Test",
        duracion_minutos=45,
        precio_centavos=2000000,
    )

    try:
        respuesta_norte = admin_client.get("/admin/servicios")
        respuesta_sur = admin_client_sur.get("/admin/servicios")

        assert respuesta_norte.status_code == 200
        assert respuesta_sur.status_code == 200

        assert "Servicio Exclusivo Norte Test" in respuesta_norte.text
        assert "Servicio Exclusivo Sur Test" not in respuesta_norte.text

        assert "Servicio Exclusivo Sur Test" in respuesta_sur.text
        assert "Servicio Exclusivo Norte Test" not in respuesta_sur.text

    finally:
        db.delete(servicio_norte)
        db.delete(servicio_sur)
        db.commit()


def test_panel_servicios_requiere_autenticacion(client):
    response = client.get(
        "/admin/servicios",
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/admin/login"


def test_propietario_puede_crear_servicio_desde_panel(
    db,
    barberia_sur,
    admin_client_sur,
):
    response = admin_client_sur.post(
        "/admin/servicios/nuevo",
        data={
            "nombre": "Corte y barba Test",
            "duracion_minutos": "45",
            "precio": "18500.50",
            "sena": "5000",
            "descripcion": "Corte de pelo y perfilado de barba",
        },
        follow_redirects=False,
    )

    servicio = db.scalar(
        select(Service).where(
            Service.barberia_id == barberia_sur.id,
            Service.name == "Corte y barba Test",
        )
    )

    try:
        assert response.status_code == 303
        assert response.headers["location"] == (
            "/admin/servicios?creado=1"
        )

        assert servicio is not None
        assert servicio.duration_minutes == 45
        assert servicio.price_cents == 1850050
        assert servicio.deposit_cents == 500000
        assert servicio.description == (
            "Corte de pelo y perfilado de barba"
        )
        assert servicio.active is True

        # Verificar que aparece en el panel de Sur.
        listado = admin_client_sur.get("/admin/servicios")

        assert listado.status_code == 200
        assert "Corte y barba Test" in listado.text

    finally:
        if servicio is not None:
            db.delete(servicio)
            db.commit()


def test_edicion_http_respeta_aislamiento(
    db,
    barberia_sur,
    admin_client,
    admin_client_sur,
):
    servicio = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte Original Test",
        duracion_minutos=30,
        precio_centavos=1500000,
    )

    try:
        url = f"/admin/servicios/{servicio.id}"

        # Norte intenta abrir el servicio de Sur.
        respuesta_ajena = admin_client.get(
            url,
            follow_redirects=False,
        )
        assert respuesta_ajena.status_code == 404

        # Norte intenta modificarlo.
        respuesta_ajena_post = admin_client.post(
            url,
            data={
                "nombre": "Servicio Hackeado",
                "duracion_minutos": "10",
                "precio": "100",
                "sena": "0",
                "descripcion": "",
            },
            follow_redirects=False,
        )
        assert respuesta_ajena_post.status_code == 404

        db.refresh(servicio)
        assert servicio.name == "Corte Original Test"
        assert servicio.price_cents == 1500000

        # Sur sí puede modificar su propio servicio.
        respuesta_propia = admin_client_sur.post(
            url,
            data={
                "nombre": "Corte Actualizado Test",
                "duracion_minutos": "45",
                "precio": "22000.50",
                "sena": "5000",
                "descripcion": "Servicio actualizado",
            },
            follow_redirects=False,
        )

        assert respuesta_propia.status_code == 303

        db.refresh(servicio)

        assert servicio.name == "Corte Actualizado Test"
        assert servicio.duration_minutes == 45
        assert servicio.price_cents == 2200050
        assert servicio.deposit_cents == 500000
        assert servicio.description == "Servicio actualizado"

    finally:
        db.delete(servicio)
        db.commit()


def test_estado_http_respeta_aislamiento(
    db,
    barberia_sur,
    admin_client,
    admin_client_sur,
):
    servicio = crear_servicio(
        db,
        barberia_id=barberia_sur.id,
        nombre="Corte Estado HTTP Test",
        duracion_minutos=40,
        precio_centavos=1800000,
    )

    try:
        url = f"/admin/servicios/{servicio.id}/estado"

        # Norte intenta desactivar un servicio de Sur.
        respuesta_ajena = admin_client.post(
            url,
            data={"active": "0"},
            follow_redirects=False,
        )

        assert respuesta_ajena.status_code == 404

        db.refresh(servicio)
        assert servicio.active is True

        # Sur desactiva su propio servicio.
        respuesta_desactivar = admin_client_sur.post(
            url,
            data={"active": "0"},
            follow_redirects=False,
        )

        assert respuesta_desactivar.status_code == 303
        assert respuesta_desactivar.headers["location"] == (
            "/admin/servicios?actualizado=1"
        )

        db.refresh(servicio)
        assert servicio.active is False

        # Sur vuelve a activarlo.
        respuesta_activar = admin_client_sur.post(
            url,
            data={"active": "1"},
            follow_redirects=False,
        )

        assert respuesta_activar.status_code == 303

        db.refresh(servicio)
        assert servicio.active is True

    finally:
        db.delete(servicio)
        db.commit()

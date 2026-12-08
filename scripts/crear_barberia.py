
"""Alta administrada de barberías y propietarios."""

from __future__ import annotations

import sys
from getpass import getpass

from app.database import SessionLocal
from app.services.barberias import (
    BarberiaRegistrationError,
    crear_barberia,
)


def main() -> int:
    print("=== Alta de nueva barbería ===")

    nombre = input("Nombre de la barbería: ").strip()
    email = input("Email del propietario: ").strip()
    password = getpass("Contraseña del propietario: ")
    confirmacion = getpass("Repetir contraseña: ")

    if password != confirmacion:
        print("Error: las contraseñas no coinciden.")
        return 1

    with SessionLocal() as db:
        try:
            barberia = crear_barberia(
                db,
                nombre=nombre,
                email_propietario=email,
                password=password,
            )
        except BarberiaRegistrationError as exc:
            print(f"Error: {exc}")
            return 1

    print()
    print("Barbería creada correctamente.")
    print(f"Nombre: {barberia.nombre}")
    print(f"Slug: {barberia.slug}")
    print(f"Propietario: {email.lower()}")
    print(f"Subdominio: {barberia.slug}.tuapp.com")
    return 0


if __name__ == "__main__":
    sys.exit(main())

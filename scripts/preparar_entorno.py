#!/usr/bin/env python3
"""Crea secretos locales una vez y materializa los Secret de Kubernetes."""
import argparse
import json
import os
import secrets
from urllib.parse import quote

from configuracion import RAIZ, leer_entorno


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mostrar-credenciales", action="store_true", help="Muestra las credenciales de laboratorio en esta terminal.")
    args = parser.parse_args()
    archivo = RAIZ / ".env"
    creado = not archivo.exists()
    if creado:
        valores = {
            "AUTH_DB_NAME": "authdb", "AUTH_DB_USER": "authuser",
            "AUTH_DB_PASSWORD": secrets.token_urlsafe(24),
            "CATALOG_DB_NAME": "catalogdb", "CATALOG_DB_USER": "cataloguser",
            "CATALOG_DB_PASSWORD": secrets.token_urlsafe(24),
            "AUTH_DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "CATALOG_DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "JWT_SECRET": secrets.token_urlsafe(64),
            "JWT_ISSUER": "estante-auth", "JWT_AUDIENCE": "estante-catalogo",
            "JWT_EXPIRATION_SECONDS": "3600",
            "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1,auth-service,catalog-service,estante.local",
            "DEMO_ADMIN_EMAIL": "admin@estante.local",
            "DEMO_ADMIN_PASSWORD": "Estante-" + secrets.token_urlsafe(12) + "-8",
            "DEMO_ADMIN_NAME": "Administración Estante",
            "DEMO_READER_PASSWORD": "Lector-" + secrets.token_urlsafe(12) + "-8",
            "AUTH_LOGIN_RATE": "10", "AUTH_REGISTER_RATE": "6", "CATALOG_RATE": "120",
            "AUTH_CONNECT_TIMEOUT": "1", "AUTH_READ_TIMEOUT": "2", "AUTH_RETRIES": "3",
            "FRONTEND_PORT": "8080", "AUTH_PORT": "8001", "CATALOG_PORT": "8002",
        }
        with archivo.open("x", encoding="utf-8", newline="\n") as salida:
            salida.write("# Entorno local generado. No subir a Git ni mostrar en capturas.\n")
            salida.writelines(f"{clave}={valor}\n" for clave, valor in valores.items())
        try:
            os.chmod(archivo, 0o600)
        except OSError:
            pass
    valores = leer_entorno()
    necesarias = ["AUTH_DB_NAME", "AUTH_DB_USER", "AUTH_DB_PASSWORD", "CATALOG_DB_NAME", "CATALOG_DB_USER", "CATALOG_DB_PASSWORD", "AUTH_DJANGO_SECRET_KEY", "CATALOG_DJANGO_SECRET_KEY", "JWT_SECRET", "DEMO_ADMIN_EMAIL", "DEMO_ADMIN_PASSWORD"]
    faltantes = [clave for clave in necesarias if not valores.get(clave) or "REEMPLAZAR" in valores[clave]]
    if faltantes:
        raise SystemExit("Completa valores válidos en .env: " + ", ".join(faltantes) + ". No se sobrescribió tu archivo.")
    for clave in ["AUTH_DJANGO_SECRET_KEY", "CATALOG_DJANGO_SECRET_KEY", "JWT_SECRET"]:
        if len(valores[clave]) < 50:
            raise SystemExit(f"{clave} debe tener al menos 50 caracteres aleatorios.")
    # Compose recibe la URL interpolada. Este requisito evita ambigüedades de URL y .env.
    for clave in ["AUTH_DB_PASSWORD", "CATALOG_DB_PASSWORD"]:
        if quote(valores[clave], safe="-_") != valores[clave]:
            raise SystemExit(f"Usa caracteres seguros para URL en {clave} (letras, números, guion y guion bajo).")

    def secreto(nombre, datos):
        return {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": nombre, "namespace": "estante"}, "type": "Opaque", "stringData": datos}

    auth_url = "postgresql://{AUTH_DB_USER}:{AUTH_DB_PASSWORD}@auth-db:5432/{AUTH_DB_NAME}".format(**valores)
    catalog_url = "postgresql://{CATALOG_DB_USER}:{CATALOG_DB_PASSWORD}@catalog-db:5432/{CATALOG_DB_NAME}".format(**valores)
    datos = [
        secreto("auth-db-secret", {"POSTGRES_DB": valores["AUTH_DB_NAME"], "POSTGRES_USER": valores["AUTH_DB_USER"], "POSTGRES_PASSWORD": valores["AUTH_DB_PASSWORD"]}),
        secreto("catalog-db-secret", {"POSTGRES_DB": valores["CATALOG_DB_NAME"], "POSTGRES_USER": valores["CATALOG_DB_USER"], "POSTGRES_PASSWORD": valores["CATALOG_DB_PASSWORD"]}),
        secreto("auth-secret", {"DATABASE_URL": auth_url, "DJANGO_SECRET_KEY": valores["AUTH_DJANGO_SECRET_KEY"], "JWT_SECRET": valores["JWT_SECRET"], "DEMO_ADMIN_EMAIL": valores["DEMO_ADMIN_EMAIL"], "DEMO_ADMIN_PASSWORD": valores["DEMO_ADMIN_PASSWORD"], "DEMO_ADMIN_NAME": valores.get("DEMO_ADMIN_NAME", "Administración Estante"), "DEMO_READER_PASSWORD": valores.get("DEMO_READER_PASSWORD", "")}),
        secreto("catalog-secret", {"DATABASE_URL": catalog_url, "DJANGO_SECRET_KEY": valores["CATALOG_DJANGO_SECRET_KEY"], "JWT_SECRET": valores["JWT_SECRET"]}),
    ]
    ruta_secretos = RAIZ / "k8s" / "secret.generated.yaml"
    ruta_secretos.write_text(json.dumps({"apiVersion": "v1", "kind": "List", "items": datos}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(ruta_secretos, 0o600)
    except OSError:
        pass
    print("Entorno creado." if creado else "Entorno conservado; secretos de Kubernetes sincronizados.")
    if creado or args.mostrar_credenciales:
        print("Acceso de administración:")
        print("  Correo:", valores["DEMO_ADMIN_EMAIL"])
        print("  Contraseña:", valores["DEMO_ADMIN_PASSWORD"])
        print("Guarda estos datos. Ocúltalos al tomar capturas.")
    else:
        print("Credenciales: consulta .env o añade --mostrar-credenciales.")
    print("Siguiente paso: docker compose up --build -d")


if __name__ == "__main__":
    main()

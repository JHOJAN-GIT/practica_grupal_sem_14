"""Crea cuentas de laboratorio de forma atómica, sin modificar cuentas existentes."""
import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from usuarios.models import Usuario

class Command(BaseCommand):
    help = 'Crea las cuentas de demostración de forma idempotente y atómica.'

    @staticmethod
    def crear_cuenta(correo, nombre, clave, rol):
        usuario, creado = Usuario.objects.get_or_create(correo=correo, defaults={'nombre': nombre, 'rol': rol, 'is_staff': rol == 'administrador'})
        if creado:
            # El registro no será visible ni persistirá si validación/hash/save falla.
            validate_password(clave, usuario)
            usuario.set_password(clave)
            usuario.save(update_fields=['password'])
        return creado

    def handle(self, *args, **options):
        correo = os.getenv('DEMO_ADMIN_EMAIL', 'admin@estante.local').strip().lower()
        clave = os.getenv('DEMO_ADMIN_PASSWORD', '')
        if not clave:
            raise CommandError('Define DEMO_ADMIN_PASSWORD para crear la cuenta de demostración.')
        nombre = os.getenv('DEMO_ADMIN_NAME', 'Administración Estante')
        clave_lector = os.getenv('DEMO_READER_PASSWORD', '')
        try:
            with transaction.atomic():
                creado = self.crear_cuenta(correo, nombre, clave, 'administrador')
                if clave_lector:
                    self.crear_cuenta('lector@estante.local', 'Consulta Estante', clave_lector, 'lector')
        except ValidationError as exc:
            raise CommandError('La contraseña de demostración no cumple la política: ' + ' '.join(exc.messages)) from exc
        self.stdout.write(self.style.SUCCESS('Cuenta administradora creada.' if creado else 'Cuenta administradora existente; datos conservados.'))
        if clave_lector:
            self.stdout.write('Cuenta lectora disponible.')

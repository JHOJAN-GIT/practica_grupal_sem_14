from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db.models.functions import Lower

class GestorUsuario(BaseUserManager):
    def create_user(self, correo, password=None, **extra):
        usuario = self.model(correo=self.normalize_email(correo).lower(), **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario
    def create_superuser(self, correo, password=None, **extra):
        extra.update(rol='administrador', is_staff=True, is_superuser=True)
        return self.create_user(correo, password, **extra)

class Usuario(AbstractBaseUser, PermissionsMixin):
    ROLES = [('administrador', 'Administrador'), ('lector', 'Lector')]
    correo = models.EmailField(unique=True)
    nombre = models.CharField(max_length=100)
    rol = models.CharField(max_length=20, choices=ROLES, default='lector')
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    version_token = models.PositiveIntegerField(default=1)
    creado_en = models.DateTimeField(auto_now_add=True)
    objects = GestorUsuario()
    USERNAME_FIELD = 'correo'
    REQUIRED_FIELDS = ['nombre']
    class Meta:
        constraints = [models.UniqueConstraint(Lower('correo'), name='correo_unico_sin_mayusculas')]
    def save(self, *args, **kwargs):
        self.correo = self.correo.strip().lower()
        super().save(*args, **kwargs)
    def __str__(self):
        return self.correo

class VentanaSolicitud(models.Model):
    clave = models.CharField(max_length=64)
    inicio = models.BigIntegerField(db_index=True)
    intentos = models.PositiveIntegerField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['clave', 'inicio'], name='ventana_unica')]

class MetricaSolicitud(models.Model):
    metodo = models.CharField(max_length=8)
    ruta = models.CharField(max_length=160)
    estado = models.PositiveSmallIntegerField()
    cantidad = models.PositiveBigIntegerField(default=0)
    segundos = models.FloatField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['metodo', 'ruta', 'estado'], name='metrica_unica')]

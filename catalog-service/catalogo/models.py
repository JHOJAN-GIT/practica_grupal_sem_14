from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

class Producto(models.Model):
    CATEGORIAS = ['Papelería', 'Tecnología', 'Organización', 'Accesorios']
    COLORES = ['terracota', 'salvia', 'azul', 'arena', 'ciruela']
    ICONOS = ['cuaderno', 'mochila', 'lampara', 'audifonos', 'botella', 'teclado', 'organizador', 'lapiz']
    nombre = models.CharField(max_length=120)
    codigo = models.CharField(max_length=32, unique=True)
    descripcion = models.TextField(blank=True, max_length=1200)
    categoria = models.CharField(max_length=24, choices=[(v, v) for v in CATEGORIAS])
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    existencias = models.PositiveIntegerField(default=0)
    stock_minimo = models.PositiveIntegerField(default=5)
    estado = models.CharField(max_length=8, choices=[('activo', 'Activo'), ('inactivo', 'Inactivo')], default='activo')
    color = models.CharField(max_length=12, choices=[(v, v) for v in COLORES], default='terracota')
    icono = models.CharField(max_length=12, choices=[(v, v) for v in ICONOS], default='cuaderno')
    imagen_url = models.URLField(max_length=500, blank=True, default='')
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['nombre', 'id']
        constraints = [models.CheckConstraint(condition=Q(precio__gte=0), name='precio_no_negativo'), models.UniqueConstraint(Lower('codigo'), name='codigo_unico_sin_mayusculas')]
    def __str__(self):
        return self.nombre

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

class CargaInicial(models.Model):
    """Marca una carga de datos completada; no resucita productos borrados."""
    clave = models.CharField(max_length=64, primary_key=True)
    completada_en = models.DateTimeField(auto_now_add=True)

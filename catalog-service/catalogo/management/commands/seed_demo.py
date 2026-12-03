from django.core.management.base import BaseCommand
from django.db import transaction
from catalogo.models import Producto, CargaInicial

PRODUCTOS = [
    (
        'Cuaderno de tapa dura', 'PAP-001',
        '120 hojas punteadas, papel de 100 g y elástico de cierre. Formato A5.',
        'Papelería', '29.90', 48, 8, 'activo', 'terracota', 'cuaderno',
        'https://images.unsplash.com/photo-1517842645767-c639042777db?w=600&q=80',
    ),
    (
        'Lápices de grafito', 'PAP-002',
        'Caja de 12 lápices HB de madera. Trazo suave para notas y bocetos.',
        'Papelería', '14.50', 35, 10, 'activo', 'arena', 'lapiz',
        'https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=600&q=80',
    ),
    (
        'Agenda semanal', 'PAP-003',
        'Agenda sin fecha con vista semanal, separador de tela y 160 páginas.',
        'Papelería', '39.90', 18, 5, 'activo', 'ciruela', 'cuaderno',
        'https://images.unsplash.com/photo-1506784365847-bbad939e9335?w=600&q=80',
    ),
    (
        'Libreta de bolsillo', 'PAP-004',
        'Libreta A6 de hojas lisas. Cubierta flexible de cartón reciclado.',
        'Papelería', '12.90', 4, 6, 'activo', 'salvia', 'cuaderno',
        'https://images.unsplash.com/photo-1531346878377-a5be20888e57?w=600&q=80',
    ),
    (
        'Audífonos inalámbricos', 'TEC-001',
        'Diseño de diadema, micrófono integrado y conexión Bluetooth.',
        'Tecnología', '129.00', 15, 4, 'activo', 'azul', 'audifonos',
        'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600&q=80',
    ),
    (
        'Teclado compacto', 'TEC-002',
        'Teclado de 78 teclas, distribución en español y conexión USB.',
        'Tecnología', '89.90', 3, 5, 'activo', 'arena', 'teclado',
        'https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=600&q=80',
    ),
    (
        'Lámpara de escritorio', 'TEC-003',
        'Luz LED regulable, cuello articulado y base metálica estable.',
        'Tecnología', '79.00', 12, 3, 'activo', 'terracota', 'lampara',
        'https://images.unsplash.com/photo-1534073828943-f801091bb18c?w=600&q=80',
    ),
    (
        'Organizador de escritorio', 'ORG-001',
        'Tres compartimentos para lápices, notas y accesorios de trabajo.',
        'Organización', '34.90', 24, 6, 'activo', 'salvia', 'organizador',
        'https://images.unsplash.com/photo-1593642632559-0c6d3fc62b89?w=600&q=80',
    ),
    (
        'Bandeja para documentos', 'ORG-002',
        'Bandeja apilable para documentos A4. Acabado mate y base firme.',
        'Organización', '24.90', 20, 5, 'activo', 'azul', 'organizador',
        'https://images.unsplash.com/photo-1568667256549-094345857637?w=600&q=80',
    ),
    (
        'Mochila urbana', 'ACC-001',
        'Compartimento acolchado para portátil de 15 pulgadas y bolsillo frontal.',
        'Accesorios', '149.00', 8, 3, 'activo', 'ciruela', 'mochila',
        'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=600&q=80',
    ),
    (
        'Botella térmica', 'ACC-002',
        'Botella de acero de 500 ml, tapa hermética y acabado texturizado.',
        'Accesorios', '59.90', 0, 5, 'activo', 'salvia', 'botella',
        'https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=600&q=80',
    ),
    (
        'Estuche de tela', 'ACC-003',
        'Estuche de algodón con cierre y espacio para tus útiles de uso diario.',
        'Accesorios', '19.90', 10, 3, 'inactivo', 'terracota', 'organizador',
        'https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600&q=80',
    ),
]


class Command(BaseCommand):
    help = 'Carga doce productos una sola vez por base de datos, conservando ediciones y eliminaciones posteriores.'

    def handle(self, *args, **options):
        nuevos = 0
        campos = (
            'nombre', 'codigo', 'descripcion', 'categoria', 'precio',
            'existencias', 'stock_minimo', 'estado', 'color', 'icono', 'imagen_url',
        )
        with transaction.atomic():
            _, inicializar = CargaInicial.objects.select_for_update().get_or_create(clave='productos_demo_v1')
            if inicializar:
                for fila in PRODUCTOS:
                    datos = dict(zip(campos, fila))
                    codigo = datos.pop('codigo')
                    _, creado = Producto.objects.get_or_create(codigo=codigo, defaults=datos)
                    nuevos += int(creado)
        if inicializar:
            self.stdout.write(self.style.SUCCESS(f'Catálogo preparado: {nuevos} productos nuevos.'))
        else:
            self.stdout.write('Carga inicial ya realizada; se conservan las ediciones y eliminaciones del catálogo.')

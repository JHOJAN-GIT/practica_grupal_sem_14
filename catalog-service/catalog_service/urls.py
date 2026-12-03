from django.urls import path
from . import views
from .infra import metricas
urlpatterns = [
    path('api/catalogo/productos/', views.productos, name='productos'),
    path('api/catalogo/productos/<int:producto_id>/', views.detalle, name='detalle_producto'),
    path('api/catalogo/resumen/', views.resumen, name='resumen'),
    path('api/catalogo/categorias/', views.categorias, name='categorias'),
    path('health/', views.health, name='health'),
    path('ready/', views.ready, name='ready'),
    path('live/', views.live, name='live'),
    path('metrics/', metricas, name='metrics'),
]

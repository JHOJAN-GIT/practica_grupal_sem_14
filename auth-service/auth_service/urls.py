from django.urls import path
from . import views
from .infra import metricas
urlpatterns = [
    path('api/auth/registro/', views.registro, name='registro'),
    path('api/auth/login/', views.login, name='login'),
    path('api/auth/perfil/', views.perfil, name='perfil'),
    path('api/auth/cambiar-contrasena/', views.cambiar_contrasena, name='cambiar_contrasena'),
    path('health/', views.health, name='health'),
    path('ready/', views.health, name='ready'),
    path('live/', views.live, name='live'),
    path('metrics/', metricas, name='metrics'),
]

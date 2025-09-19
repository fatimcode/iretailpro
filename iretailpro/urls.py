from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView
from core import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('core/', include('core.urls')),
    # Route directe pour le dashboard admin
    path('admin/dashboard/', include('core.urls')),
] 
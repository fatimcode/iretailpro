"""
URL configuration for boutique_saas project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from core import views as core_views

urlpatterns = [
    # Notre URL personnalisée a la priorité
    path('admin/configuration/', core_views.admin_configuration, name='admin_configuration'),
    path('admin/configuration/paiement/', core_views.configuration_paiement, name='configuration_paiement'),
    path('admin/configuration/livraison/', core_views.configuration_livraison, name='configuration_livraison'),
    path('admin/configuration/securite/', core_views.configuration_securite, name='configuration_securite'),
    
    # Ensuite, les URLs de l'admin Django
    path('admin/', admin.site.urls),
    
    # Et enfin, les URLs de notre application
    path('', include('core.urls')),
]

# Ajouter les URLs pour les fichiers statiques en mode développement
if settings.DEBUG:
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

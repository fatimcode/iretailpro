#!/usr/bin/env python
import os
import django

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
django.setup()

from core.models import User

# Créer ou promouvoir un admin rapidement
users = User.objects.all()
if users.exists():
    # Promouvoir le premier utilisateur
    user = users.first()
    user.role = 'admin'
    user.is_staff = True
    user.is_superuser = True
    user.save()
    print(f"✅ {user.username} promu admin")
else:
    # Créer un admin
    admin = User.objects.create_user(
        username='admin',
        password='admin123',
        role='admin',
        is_staff=True,
        is_superuser=True
    )
    print(f"✅ Admin créé: {admin.username}")

print("Reconnectez-vous pour accéder à l'ajout de produits")

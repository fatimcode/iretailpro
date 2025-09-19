#!/usr/bin/env python
import os
import django

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
django.setup()

from core.models import User

# Vérifier les utilisateurs existants
users = User.objects.all()
print("=== UTILISATEURS EXISTANTS ===")
for user in users:
    print(f"Username: {user.username}")
    print(f"Role: {user.role}")
    print(f"Is Admin: {user.role == 'admin'}")
    print(f"Is Active: {user.is_active}")
    print(f"Is Staff: {user.is_staff}")
    print(f"Is Superuser: {user.is_superuser}")
    print("---")

# Créer un admin si aucun n'existe
admin_users = User.objects.filter(role='admin')
if not admin_users.exists():
    print("\n=== CRÉATION D'UN ADMIN ===")
    admin = User.objects.create_user(
        username='admin',
        email='admin@iretailpro.com',
        password='admin123',
        role='admin',
        is_staff=True,
        is_superuser=True
    )
    print(f"Admin créé: {admin.username} (role: {admin.role})")
else:
    print(f"\n=== ADMIN EXISTANT ===")
    for admin in admin_users:
        print(f"Admin: {admin.username} (role: {admin.role})")

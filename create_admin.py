#!/usr/bin/env python
"""
Script pour créer un utilisateur admin ou promouvoir un utilisateur existant
"""
import os
import sys
import django

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
django.setup()

from django.contrib.auth import get_user_model
from core.models import User

def create_or_promote_admin():
    """Créer ou promouvoir un utilisateur admin"""
    
    # Vérifier s'il y a déjà un admin
    admin_users = User.objects.filter(role='admin')
    if admin_users.exists():
        print("Admin(s) existant(s):")
        for admin in admin_users:
            print(f"  - {admin.username} ({admin.email})")
        return admin_users.first()
    
    # Vérifier s'il y a des utilisateurs existants
    existing_users = User.objects.all()
    if existing_users.exists():
        print("Utilisateurs existants:")
        for i, user in enumerate(existing_users):
            print(f"  {i+1}. {user.username} (role: {user.role})")
        
        # Promouvoir le premier utilisateur
        user_to_promote = existing_users.first()
        user_to_promote.role = 'admin'
        user_to_promote.is_staff = True
        user_to_promote.is_superuser = True
        user_to_promote.save()
        
        print(f"\n✅ {user_to_promote.username} promu admin avec succès!")
        return user_to_promote
    
    # Créer un nouvel admin
    admin_user = User.objects.create_user(
        username='admin',
        email='admin@iretailpro.com',
        password='admin123',
        role='admin',
        is_staff=True,
        is_superuser=True
    )
    
    print(f"✅ Nouvel admin créé: {admin_user.username}")
    print(f"   Email: {admin_user.email}")
    print(f"   Mot de passe: admin123")
    
    return admin_user

if __name__ == "__main__":
    try:
        admin = create_or_promote_admin()
        print(f"\nPour tester l'ajout de produits:")
        print(f"1. Connectez-vous avec: {admin.username}")
        print(f"2. Mot de passe: admin123 (si nouveau compte)")
        print(f"3. Cliquez sur 'Ajouter un Produit' dans le dashboard")
    except Exception as e:
        print(f"Erreur: {e}")

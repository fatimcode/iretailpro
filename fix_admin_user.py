#!/usr/bin/env python
import os
import django

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
django.setup()

from core.models import User

def fix_admin_user():
    print("=== CORRECTION DES PERMISSIONS ADMIN ===")
    
    # Lister tous les utilisateurs
    users = User.objects.all()
    print(f"Utilisateurs trouvés: {users.count()}")
    
    for user in users:
        print(f"- {user.username}: role={user.role}, active={user.is_active}")
    
    # Chercher un utilisateur existant à promouvoir admin
    if users.exists():
        # Prendre le premier utilisateur et le faire admin
        first_user = users.first()
        print(f"\nPromotion de '{first_user.username}' en admin...")
        
        first_user.role = 'admin'
        first_user.is_staff = True
        first_user.is_superuser = True
        first_user.save()
        
        print(f"✅ {first_user.username} est maintenant admin")
        print(f"   - Role: {first_user.role}")
        print(f"   - Staff: {first_user.is_staff}")
        print(f"   - Superuser: {first_user.is_superuser}")
        
        return first_user
    else:
        # Créer un nouvel admin
        print("\nCréation d'un nouvel utilisateur admin...")
        admin_user = User.objects.create_user(
            username='admin',
            email='admin@iretailpro.com',
            password='admin123',
            role='admin',
            is_staff=True,
            is_superuser=True
        )
        print(f"✅ Admin créé: {admin_user.username}")
        return admin_user

if __name__ == "__main__":
    fix_admin_user()

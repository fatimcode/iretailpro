import os
import sys
import django

# Ajouter le répertoire du projet au path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from core.models import User

def test_product_add():
    print("=== TEST D'AJOUT DE PRODUIT ===")
    
    # Vérifier les utilisateurs existants
    users = User.objects.all()
    print(f"Nombre d'utilisateurs: {users.count()}")
    
    for user in users:
        print(f"- {user.username}: role={user.role}, active={user.is_active}")
    
    # Créer un admin de test si nécessaire
    admin_user = None
    try:
        admin_user = User.objects.get(username='admin')
        print(f"Admin existant trouvé: {admin_user.username}")
    except User.DoesNotExist:
        admin_user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='admin123',
            role='admin'
        )
        print(f"Admin créé: {admin_user.username}")
    
    # Test de connexion et d'accès
    client = Client()
    
    # Test de connexion
    login_success = client.login(username='admin', password='admin123')
    print(f"Connexion admin réussie: {login_success}")
    
    if login_success:
        # Test d'accès à la page d'ajout
        response = client.get('/produits/add/')
        print(f"Accès à /produits/add/: Status {response.status_code}")
        
        if response.status_code == 200:
            print("✅ Page d'ajout accessible")
        elif response.status_code == 302:
            print(f"❌ Redirection vers: {response.url}")
        else:
            print(f"❌ Erreur: {response.status_code}")
    
    return admin_user

if __name__ == "__main__":
    test_product_add()

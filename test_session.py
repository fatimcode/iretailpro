#!/usr/bin/env python
"""
Script de test pour vérifier les sessions Django
"""
import os
import sys
import django
import requests
import json

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iretailpro.settings')
sys.path.append('c:\\Users\\Hp\\Desktop\\iretailpro')
django.setup()

def test_add_to_cart_direct():
    """Test direct de l'endpoint add_to_cart"""
    print("=== Test direct de l'endpoint ===")
    
    # URL de l'endpoint
    url = 'http://127.0.0.1:8000/karl/add-to-cart/'
    
    # Créer une session
    session = requests.Session()
    
    # D'abord, récupérer le token CSRF depuis une page
    csrf_url = 'http://127.0.0.1:8000/karl/boutique/'
    response = session.get(csrf_url)
    
    if response.status_code == 200:
        # Extraire le token CSRF
        csrf_token = None
        for cookie in session.cookies:
            if cookie.name == 'csrftoken':
                csrf_token = cookie.value
                break
        
        if not csrf_token:
            print("Token CSRF non trouvé dans les cookies")
            return
        
        print(f"Token CSRF: {csrf_token}")
        
        # Données à envoyer
        data = {
            'product_id': '1',
            'quantity': 1
        }
        
        # Headers
        headers = {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrf_token,
            'Referer': csrf_url
        }
        
        # Envoyer la requête POST
        response = session.post(url, data=json.dumps(data), headers=headers)
        
        print(f"Status code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            # Maintenant tester la page panier
            cart_url = 'http://127.0.0.1:8000/karl/panier/'
            cart_response = session.get(cart_url)
            
            print(f"Cart page status: {cart_response.status_code}")
            
            # Chercher les informations de debug dans la réponse
            if 'Debug:' in cart_response.text:
                start = cart_response.text.find('Debug:')
                end = cart_response.text.find('</div>', start)
                debug_info = cart_response.text[start:end]
                print(f"Debug info from cart page: {debug_info}")
            else:
                print("Pas d'info de debug trouvée dans la page panier")
    else:
        print(f"Erreur lors de la récupération de la page boutique: {response.status_code}")

if __name__ == '__main__':
    test_add_to_cart_direct()

#!/usr/bin/env python
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
django.setup()

from core.models import Produit

# Vérifier les produits existants
produits = Produit.objects.all()
print(f"Nombre de produits: {produits.count()}")

for produit in produits:
    print(f"- {produit.code}: {produit.nom} (actif: {produit.actif})")

# Test de création simple
try:
    test_produit = Produit.objects.create(
        code='TEST001',
        nom='Produit Test',
        description='Test depuis script',
        prix_ht=29.99,
        stock_actuel=10,
        actif=True
    )
    print(f"✅ Produit test créé: {test_produit.id}")
except Exception as e:
    print(f"❌ Erreur: {e}")

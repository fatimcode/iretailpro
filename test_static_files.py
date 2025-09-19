#!/usr/bin/env python
"""
Script pour tester l'accès aux fichiers statiques
"""
import os
from pathlib import Path

def test_static_files():
    """Teste la présence des fichiers statiques product-img"""
    base_dir = Path(__file__).parent
    static_dir = base_dir / 'static' / 'static-e' / 'img' / 'product-img'
    
    print(f"Vérification du répertoire: {static_dir}")
    print(f"Répertoire existe: {static_dir.exists()}")
    
    if static_dir.exists():
        files = list(static_dir.glob('*.jpg'))
        print(f"Fichiers trouvés: {len(files)}")
        for file in sorted(files):
            print(f"  - {file.name} ({file.stat().st_size} bytes)")
    
    # Test d'accès direct
    test_file = static_dir / 'product-1.jpg'
    print(f"\nTest fichier product-1.jpg:")
    print(f"  Existe: {test_file.exists()}")
    if test_file.exists():
        print(f"  Taille: {test_file.stat().st_size} bytes")
        print(f"  URL attendue: /static/static-e/img/product-img/product-1.jpg")

if __name__ == '__main__':
    test_static_files()

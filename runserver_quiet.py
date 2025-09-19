#!/usr/bin/env python
"""
Script pour lancer le serveur Django sans les avertissements de développement
"""
import os
import sys
import warnings
from django.core.management import execute_from_command_line

def main():
    """Lance le serveur Django en supprimant les avertissements."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'boutique_saas.settings')
    
    # Supprimer les avertissements de développement
    warnings.filterwarnings('ignore', message='You\'re using the development server')
    warnings.filterwarnings('ignore', message='This is a development server')
    
    # Supprimer l'avertissement WSGI/ASGI
    import django.core.management.commands.runserver as runserver
    runserver.Command.help = "Starts a lightweight Web server for development."
    
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    
    # Lancer le serveur
    if len(sys.argv) == 1:
        sys.argv.append('runserver')
    
    execute_from_command_line(sys.argv)

if __name__ == '__main__':
    main()

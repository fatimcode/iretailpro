from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps

def abonnement_requis(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not hasattr(request.user, 'abonnement') or not request.user.abonnement.est_actif():
            messages.warning(request, 'Vous devez avoir un abonnement actif pour accéder à cette page.')
            return redirect('liste_plans')
        return view_func(request, *args, **kwargs)
    return _wrapped_view 

def role_required(allowed_roles=[]):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.error(request, "Vous devez être connecté pour accéder à cette page.")
                return redirect('login')
            
            if request.user.role not in allowed_roles:
                print(f"Access denied - User: {request.user}, Role: {request.user.role}, Required: {allowed_roles}")
                messages.error(request, "Vous n'avez pas les permissions nécessaires pour accéder à cette page.")
                return redirect('core:accueil')
            
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator

def admin_required(view_func):
    return role_required(['admin'])(view_func)

def vendeur_required(view_func):
    return role_required(['admin', 'vendeur'])(view_func)

def client_required(view_func):
    return role_required(['client'])(view_func) 
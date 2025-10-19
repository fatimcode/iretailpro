from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib.auth import views as auth_views
from django.core.paginator import Paginator
from .decorators import admin_required, vendeur_required
from django.db.models import Q, Sum, Count
from django.utils import timezone
from datetime import datetime, timedelta
from decimal import Decimal
import json
from .models import *
from .forms import (
    RegistrationForm, TwoFactorForm, UserForm, CategorieForm, 
    ProduitForm, CommandeForm, CommandeItemForm, CommandeItemFormSet,
    PaiementForm, PlanForm, 
    AbonnementForm, FactureForm, MouvementStockAddForm,
    MouvementStockEditForm, MouvementStockDeleteForm, StockEntreeForm,
    VarianteProduitForm, ConfigurationGeneraleForm, ClientForm, NotificationSettingsForm,
    PaiementConfigurationForm, ConfigurationLivraisonForm, ConfigurationSecuriteForm
)
import stripe
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.db.models import Sum, Count, F, Q
from django.db.models.functions import TruncDate
from datetime import datetime, timedelta
from django.utils import timezone
import json
from django.contrib.auth import login, authenticate
from xhtml2pdf import pisa
import os
import qrcode
from io import BytesIO
import base64
from django.utils.text import slugify
from django.template.loader import get_template
from django.core.paginator import Paginator
from django.db.models import Count
from django.db import IntegrityError

stripe.api_key = settings.STRIPE_SECRET_KEY

# Create your views here.

# ===== VUES POUR LE TEMPLATE KARL-MASTER =====

def karl_index(request):
    """Vue pour la page d'accueil du template Karl-Master"""
    # Paramètres optionnels pour recherche/tri
    q = (request.GET.get('q') or '').strip()
    sort = (request.GET.get('sort') or 'date_creation').strip()
    direction = (request.GET.get('dir') or 'desc').strip()
    # Si des paramètres de catégorie sont présents, rediriger vers la boutique
    category_filter = request.GET.get('category')
    subcategory_filter = request.GET.get('subcategory')
    
    if category_filter or subcategory_filter:
        from django.shortcuts import redirect
        from django.urls import reverse
        
        # Construire l'URL de redirection vers la boutique
        shop_url = reverse('core:karl_shop')
        params = []
        if category_filter:
            params.append(f'category={category_filter}')
        if subcategory_filter:
            params.append(f'subcategory={subcategory_filter}')
        
        if params:
            shop_url += '?' + '&'.join(params)
        
        return redirect(shop_url)
    
    produits = Produit.objects.filter(actif=True)[:12]
    categories = Categorie.objects.all()
    
    # Pas de données de démo: si vide, la page affichera un état vide
    
    context = {
        'produits': produits,
        'categories': categories,
        'q': q,
        'sort': sort,
        'dir': direction,
    }
    return render(request, 'karl-master/index-pro-new.html', context)

def add_to_cart(request):
    """Ajouter un produit au panier via AJAX"""
    from django.http import JsonResponse
    from django.views.decorators.csrf import csrf_exempt
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            quantity = int(data.get('quantity', 1))
            
            # Initialiser le panier dans la session
            if 'panier' not in request.session:
                request.session['panier'] = {}
            
            panier = request.session['panier']
            
            # Ajouter ou mettre à jour la quantité
            if product_id in panier:
                panier[product_id] += quantity
            else:
                panier[product_id] = quantity
            
            # Forcer la sauvegarde de la session
            request.session['panier'] = panier
            request.session.modified = True
            
            total_items = sum(panier.values())
            
            return JsonResponse({
                'success': True,
                'message': 'Produit ajouté au panier',
                'cart_count': total_items
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Erreur: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

def update_cart_quantity(request):
    """Mettre à jour la quantité d'un produit dans le panier via AJAX"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            quantity = int(data.get('quantity', 1))
            
            if 'panier' not in request.session:
                return JsonResponse({'success': False, 'message': 'Panier vide'})
            
            panier = request.session['panier']
            
            if product_id in panier:
                if quantity > 0:
                    panier[product_id] = quantity
                else:
                    del panier[product_id]
                
                request.session['panier'] = panier
                request.session.modified = True
                
                # Calculer le nouveau total
                total_items = sum(panier.values())
                
                # Calculer le sous-total pour ce produit
                try:
                    produit = Produit.objects.get(id=product_id)
                    try:
                        unit_price = produit.prix_ttc()
                    except Exception:
                        unit_price = (produit.prix_ht * (1 + produit.tva / 100))
                    sous_total = unit_price * quantity if quantity > 0 else 0
                except Produit.DoesNotExist:
                    produit = get_demo_product(product_id)
                    sous_total = produit.prix * quantity if quantity > 0 else 0
                
                # Calculer le total du panier
                total_panier = 0
                for pid, qty in panier.items():
                    try:
                        p = Produit.objects.get(id=pid)
                        try:
                            unit_price = p.prix_ttc()
                        except Exception:
                            unit_price = (p.prix_ht * (1 + p.tva / 100))
                        total_panier += unit_price * qty
                    except Produit.DoesNotExist:
                        p = get_demo_product(pid)
                        total_panier += p.prix * qty
                
                return JsonResponse({
                    'success': True,
                    'message': 'Quantité mise à jour',
                    'cart_count': total_items,
                    'sous_total': sous_total,
                    'total_panier': total_panier
                })
            else:
                return JsonResponse({'success': False, 'message': 'Produit non trouvé dans le panier'})
                
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Erreur: {str(e)}'})
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

def remove_from_cart(request):
    """Supprimer un produit du panier via AJAX"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            
            if 'panier' not in request.session:
                return JsonResponse({'success': False, 'message': 'Panier vide'})
            
            panier = request.session['panier']
            
            if product_id in panier:
                del panier[product_id]
                request.session['panier'] = panier
                request.session.modified = True
                
                total_items = sum(panier.values())
                
                # Calculer le nouveau total du panier
                total_panier = 0
                for pid, qty in panier.items():
                    try:
                        p = Produit.objects.get(id=pid)
                        try:
                            unit_price = p.prix_ttc()
                        except Exception:
                            unit_price = (p.prix_ht * (1 + p.tva / 100))
                        total_panier += unit_price * qty
                    except Produit.DoesNotExist:
                        p = get_demo_product(pid)
                        total_panier += p.prix * qty
                
                return JsonResponse({
                    'success': True,
                    'message': 'Produit supprimé du panier',
                    'cart_count': total_items,
                    'total_panier': total_panier
                })
            else:
                return JsonResponse({'success': False, 'message': 'Produit non trouvé dans le panier'})
                
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Erreur: {str(e)}'})
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

def get_cart_count(request):
    """Obtenir le nombre d'articles dans le panier via AJAX"""
    from django.http import JsonResponse
    
    panier = request.session.get('panier', {})
    # Purger les IDs qui ne correspondent à aucun produit réel
    panier_filtre = {}
    for pid, qty in panier.items():
        try:
            if Produit.objects.filter(id=int(pid), actif=True).exists():
                panier_filtre[pid] = qty
        except Exception:
            continue
    if panier_filtre != panier:
        request.session['panier'] = panier_filtre
        request.session.modified = True
    total_items = sum(panier_filtre.values())
    
    return JsonResponse({
        'success': True,
        'cart_count': total_items
    })

 

def karl_product_details(request, product_id):
    """Vue pour la page détails produit du template Karl-Master.
    Corrige la dépendance à un champ 'categorie' inexistant sur Produit
    en calculant prudemment les produits similaires.
    """
    produit = get_object_or_404(Produit, id=product_id, actif=True)

    # Calculer des produits similaires de manière sûre
    try:
        if hasattr(produit, 'categorie') and produit.categorie is not None:
            produits_similaires = Produit.objects.filter(
                actif=True
            ).exclude(id=product_id)[:4]
        else:
            # Pas de champ categorie sur le modèle Produit, on prend d'autres produits actifs
            produits_similaires = Produit.objects.filter(actif=True).exclude(id=product_id)[:4]
    except Exception:
        produits_similaires = Produit.objects.filter(actif=True).exclude(id=product_id)[:4]

    context = {
        'produit': produit,
        'produits_similaires': produits_similaires,
    }

    return render(request, 'karl-master/product-details-pro.html', context)

def karl_index_old(request):
    """Vue pour la page d'accueil du template Karl-Master - ANCIENNE VERSION"""
    produits = Produit.objects.filter(actif=True)[:9]  # 9 produits pour l'affichage
    context = {
        'produits': produits,
    }
    return render(request, 'core/karl_index.html', context)

def karl_shop(request):
    """Vue pour la page boutique du template Karl-Master (version propre sans démo)."""
    from django.db.models import Q

    produits_qs = Produit.objects.filter(actif=True)
    categories = Categorie.objects.all().order_by('nom')

    # Recherche libre
    q = (request.GET.get('q') or '').strip()
    if q:
        produits_qs = produits_qs.filter(Q(nom__icontains=q) | Q(description__icontains=q) | Q(code__icontains=q))

    # Récupérer catégorie et sous-catégorie (id ou slug acceptés)
    category_param = (request.GET.get('category') or '').strip()
    subcategory_param = (request.GET.get('subcategory') or '').strip()

    selected_category = None
    selected_subcategory = None

    def _get_cat(param):
        if not param:
            return None
        # Essayer slug puis id
        try:
            return Categorie.objects.get(slug=param)
        except Categorie.DoesNotExist:
            try:
                return Categorie.objects.get(id=int(param))
            except Exception:
                return None

    selected_category = _get_cat(category_param)
    selected_subcategory = _get_cat(subcategory_param)

    # Si sous-catégorie sélectionnée, filtrer strictement dessus
    if selected_subcategory:
        produits_qs = produits_qs.filter(categorie=selected_subcategory)
    elif selected_category:
        # Inclure la catégorie et ses enfants (profondeur 2 simple)
        cat_ids = [selected_category.id]
        enfants = list(selected_category.sous_categories.values_list('id', flat=True))
        if enfants:
            cat_ids.extend(enfants)
            # Ajouter petits-enfants au besoin
            petits_enfants = list(Categorie.objects.filter(parent_id__in=enfants).values_list('id', flat=True))
            cat_ids.extend(petits_enfants)
        produits_qs = produits_qs.filter(categorie_id__in=cat_ids)

    # Tri optionnel
    sort = (request.GET.get('sort') or 'nom').strip()
    direction = (request.GET.get('dir') or 'asc').strip()
    allowed = {'nom', 'date_creation', 'prix_ht', 'stock_actuel'}
    if sort not in allowed:
        sort = 'nom'
    order_by = sort if direction == 'asc' else f'-{sort}'
    produits_qs = produits_qs.order_by(order_by)

    produits = produits_qs

    context = {
        'produits': produits,
        'categories': categories,
        'q': q,
        'sort': sort,
        'dir': direction,
        'selected_category': selected_category,
        'selected_subcategory': selected_subcategory,
        'category': category_param,
        'subcategory': subcategory_param,
    }
    return render(request, 'karl-master/shop-pro-enhanced.html', context)

@csrf_exempt
def karl_cart(request):
    """Page panier avec gestion des produits du panier"""
    from django.http import JsonResponse
    import json
    
    # Classe pour les produits de démonstration
    class DemoProduit:
        def __init__(self, id, nom, description, prix, image_name, categorie_nom):
            self.id = id
            self.nom = nom
            self.description = description
            self.prix = prix
            self.image_name = image_name
            self.categorie = type('obj', (object,), {'nom': categorie_nom})()
    
    # (Optionnel) Anciennes données de démo — non utilisées pour le panier réel
    produits_demo = {}
    
    # Récupérer le panier depuis la session
    panier = request.session.get('panier', {})
    items = []
    total = Decimal('0')
    panier_valide = {}

    for product_id, quantity in panier.items():
        # 1) Essayer de charger un vrai produit depuis la base
        try:
            p = Produit.objects.get(id=int(product_id), actif=True)

            # Calcul du prix unitaire: privilégier TTC si méthode dispo, sinon HT
            try:
                unit_price = p.prix_ttc()
            except Exception:
                unit_price = getattr(p, 'prix_ht', None) or getattr(p, 'prix', 0)

            # S'assurer que unit_price est bien un Decimal
            try:
                from decimal import Decimal as _D
                unit_price = _D(unit_price)
            except Exception:
                pass
            subtotal = unit_price * quantity
            total += subtotal

            items.append({
                'produit': p,
                'quantity': quantity,
                'subtotal': subtotal
            })
            # Conserver uniquement les articles valides en session
            panier_valide[str(product_id)] = quantity
            continue
        except Produit.DoesNotExist:
            pass

        # 2) Ne pas conserver d'éléments démo: ignorer et ne pas ajouter au panier
        #    (le panier sera purgé de ces IDs plus bas)
    
    # Calculer la TVA et le total TTC (approx 20%) en Decimal
    tva = total * Decimal('0.20')
    total_ttc = total + tva

    context = {
        'items': items,
        'total': total,
        'tva': tva,
        'total_ttc': total_ttc,
        'cart_count': sum(panier_valide.values()) if panier_valide else 0,
    }
    # Purger la session pour ne garder que les produits réels
    request.session['panier'] = panier_valide
    request.session.modified = True
    return render(request, 'karl-master/cart-new.html', context)

@csrf_exempt
def add_to_cart_legacy(request):
    """Ajouter un produit au panier via AJAX"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            quantity = int(data.get('quantity', 1))
            
            # Valider que le produit existe vraiment en base
            try:
                pid_int = int(product_id)
            except Exception:
                return JsonResponse({'success': False, 'message': 'ID produit invalide'})

            if not Produit.objects.filter(id=pid_int, actif=True).exists():
                return JsonResponse({'success': False, 'message': 'Produit introuvable ou inactif'})

            # Récupérer ou initialiser le panier
            panier = request.session.get('panier', {})
            
            # Ajouter ou mettre à jour la quantité
            if product_id in panier:
                panier[product_id] += quantity
            else:
                panier[product_id] = quantity
            
            # Sauvegarder dans la session
            request.session['panier'] = panier
            request.session.modified = True
            
            return JsonResponse({
                'success': True,
                'cart_count': sum(panier.values()),
                'message': 'Produit ajouté au panier'
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Erreur: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

@csrf_exempt
def update_cart_quantity_legacy(request):
    """Mettre à jour la quantité d'un produit dans le panier"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            quantity = int(data.get('quantity', 1))
            
            # Récupérer le panier
            panier = request.session.get('panier', {})
            
            if quantity > 0:
                panier[product_id] = quantity
            else:
                panier.pop(product_id, None)
            
            # Sauvegarder dans la session
            request.session['panier'] = panier
            request.session.modified = True
            
            return JsonResponse({
                'success': True,
                'cart_count': sum(panier.values()),
                'message': 'Quantité mise à jour'
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Erreur: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

@csrf_exempt
def remove_from_cart_legacy(request):
    """Supprimer un produit du panier"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            
            # Récupérer le panier
            panier = request.session.get('panier', {})
            
            # Supprimer le produit
            panier.pop(product_id, None)
            
            # Sauvegarder dans la session
            request.session['panier'] = panier
            request.session.modified = True
            
            return JsonResponse({
                'success': True,
                'cart_count': sum(panier.values()),
                'message': 'Produit supprimé du panier'
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Erreur: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

 

@csrf_exempt
def karl_checkout(request):
    """Vue professionnelle pour la page checkout avec gestion complète du panier et validation"""
    from django.http import JsonResponse
    from django.core.validators import validate_email
    from django.core.exceptions import ValidationError
    import json
    import re
    from decimal import Decimal
    
    # Classe de démo pour les produits
    class ProduitDemo:
        def __init__(self, id, nom, description, prix, image_name, categorie_nom):
            self.id = id
            self.nom = nom
            self.description = description
            self.prix = prix
            self.prix_ht = prix / 1.2  # Prix HT calculé
            self.image_name = image_name
            CategorieClass = type('Categorie', (), {'nom': categorie_nom, 'id': id})
            self.categorie = CategorieClass()
        
        def prix_ttc(self):
            return self.prix
    
    # Plus d'utilisation de produits de démonstration pour la commande
    
    if request.method == 'POST':
        # Gestion AJAX pour validation en temps réel
        if request.headers.get('Content-Type') == 'application/json':
            try:
                data = json.loads(request.body)
                action = data.get('action')
                
                if action == 'validate_field':
                    field_name = data.get('field_name')
                    field_value = data.get('field_value')
                    
                    errors = []
                    
                    # Validation selon le champ
                    if field_name == 'email':
                        try:
                            validate_email(field_value)
                        except ValidationError:
                            errors.append('Adresse email invalide')
                    
                    elif field_name == 'phone':
                        if not re.match(r'^[+]?[0-9\s\-\.\(\)]{10,}$', field_value):
                            errors.append('Numéro de téléphone invalide')
                    
                    elif field_name == 'postal_code':
                        if not re.match(r'^[0-9]{5}$', field_value):
                            errors.append('Code postal invalide (5 chiffres requis)')
                    
                    return JsonResponse({
                        'valid': len(errors) == 0,
                        'errors': errors
                    })
                    
            except Exception as e:
                return JsonResponse({'error': str(e)}, status=400)
        
        # Traitement du formulaire de commande standard (accepter les deux conventions de nommage)
        first_name = (request.POST.get('first_name') or request.POST.get('prenom') or '').strip()
        last_name = (request.POST.get('last_name') or request.POST.get('nom') or '').strip()
        email = (request.POST.get('email') or '').strip()
        phone = (request.POST.get('phone') or request.POST.get('telephone') or '').strip()
        address = (request.POST.get('address') or request.POST.get('adresse') or '').strip()
        city = (request.POST.get('city') or request.POST.get('ville') or '').strip()
        postal_code = (request.POST.get('postal_code') or request.POST.get('code_postal') or '').strip()
        country = (request.POST.get('country') or request.POST.get('pays') or '').strip()
        payment_method = (request.POST.get('payment_method') or '').strip()
        
        # Validation complète
        errors = []
        
        if not first_name:
            errors.append('Le prénom est obligatoire')
        if not last_name:
            errors.append('Le nom est obligatoire')
        
        if not email:
            errors.append('L\'email est obligatoire')
        else:
            try:
                validate_email(email)
            except ValidationError:
                errors.append('Adresse email invalide')
        
        if not phone:
            errors.append('Le téléphone est obligatoire')
        elif not re.match(r'^[+]?[0-9\s\-\.\(\)]{10,}$', phone):
            errors.append('Numéro de téléphone invalide')
        
        if not address:
            errors.append('L\'adresse est obligatoire')
        if not city:
            errors.append('La ville est obligatoire')
        
        if not postal_code:
            errors.append('Le code postal est obligatoire')
        elif not re.match(r'^[0-9]{3,10}$', postal_code):
            errors.append('Code postal invalide')
        
        if not payment_method:
            errors.append('Le mode de paiement est obligatoire')
        
        # Vérifier que le panier n'est pas vide
        panier = request.session.get('panier', {})
        if not panier:
            errors.append('Votre panier est vide')
        
        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            # Calculer le total de la commande (à partir des produits réels)
            total_commande = Decimal('0')
            items_commande = []
            
            for product_id, quantity in panier.items():
                try:
                    p = Produit.objects.get(id=int(product_id), actif=True)
                    try:
                        unit_price = p.prix_ttc()
                    except Exception:
                        unit_price = getattr(p, 'prix_ht', 0) or 0
                    unit_price = Decimal(str(unit_price))
                    subtotal = unit_price * Decimal(str(quantity))
                    total_commande += subtotal
                    items_commande.append({
                        'produit': p.nom,
                        'quantite': quantity,
                        'prix_unitaire': float(unit_price),
                        'subtotal': float(subtotal)
                    })
                except Produit.DoesNotExist:
                    continue
            
            # Créer la commande (ici on simule, dans un vrai projet on sauvegarderait en DB)
            commande_data = {
                'client': {
                    'prenom': first_name,
                    'nom': last_name,
                    'email': email,
                    'telephone': phone,
                    'adresse': address,
                    'ville': city,
                    'code_postal': postal_code,
                    'pays': country
                },
                'items': items_commande,
                'total_ht': float(total_commande / Decimal('1.20')),
                'tva': float(total_commande - (total_commande / Decimal('1.20'))),
                'total_ttc': float(total_commande),
                'mode_paiement': payment_method,
                'statut': 'en_attente_paiement'
            }
            
            # Sauvegarder la commande dans la session pour traitement ultérieur
            request.session['commande_en_cours'] = commande_data
            
            messages.success(request, f"Commande confirmée pour {first_name} {last_name}! Total: {total_commande} FCFA")
            messages.info(request, f"Mode de paiement sélectionné: {payment_method}")
            
            # Vider le panier après confirmation
            request.session['panier'] = {}
            request.session.modified = True
            
            # Redirection vers l'étape Paiement
            return redirect('core:karl_checkout_payment')
    
    # GET request - afficher le formulaire avec données du panier (réelles)
    panier = request.session.get('panier', {})
    items = []
    total_ht = Decimal('0')
    
    for product_id, quantity in panier.items():
        try:
            p = Produit.objects.get(id=int(product_id), actif=True)
            try:
                prix_ttc_unitaire = Decimal(str(p.prix_ttc()))
                prix_ht_unitaire = prix_ttc_unitaire / Decimal('1.20')
            except Exception:
                prix_ht_unitaire = Decimal(str(getattr(p, 'prix_ht', 0)))
                prix_ttc_unitaire = prix_ht_unitaire * Decimal('1.20')
            subtotal_ht = prix_ht_unitaire * Decimal(str(quantity))
            subtotal_ttc = prix_ttc_unitaire * Decimal(str(quantity))
            items.append({
                'produit': p,
                'quantite': quantity,
                'prix_ht_unitaire': prix_ht_unitaire,
                'subtotal_ht': subtotal_ht,
                'subtotal_ttc': subtotal_ttc
            })
            total_ht += subtotal_ht
        except Produit.DoesNotExist:
            continue
    
    # Calculs finaux
    tva = total_ht * Decimal('0.20')
    total_ttc = total_ht + tva
    
    context = {
        'items': items,
        'total_ht': total_ht,
        'tva': tva,
        'total_ttc': total_ttc,
        'cart_count': sum(panier.values()) if panier else 1,
        'livraison_gratuite': total_ttc >= 50,  # Livraison gratuite au-dessus de 50€
    }
    
    return render(request, 'karl-master/checkout-pro.html', context)

def karl_checkout_payment(request):
    """Étape Paiement: affiche le récapitulatif et simule l'initiation du paiement selon le mode choisi."""
    commande = request.session.get('commande_en_cours')
    if not commande:
        messages.warning(request, "Aucune commande en cours. Veuillez recommencer.")
        return redirect('core:karl_checkout')

    # Ici on pourrait initialiser un paiement réel selon commande['mode_paiement']
    # Pour l'instant, on affiche une page de paiement et un bouton "Payer maintenant".
    return render(request, 'karl-master/checkout-payment.html', {
        'commande': commande
    })

def karl_checkout_confirm(request):
    """Étape Confirmation: affiche le succès et vide la commande en cours."""
    commande = request.session.get('commande_en_cours')
    if not commande:
        messages.warning(request, "Aucune commande à confirmer.")
        return redirect('core:karl_checkout')

    # Dans un flux réel: vérifier le statut du paiement (webhook ou polling) avant de confirmer

    # Envoi d'un email de confirmation si la configuration email est présente
    try:
        from django.core.mail import send_mail
        from django.conf import settings

        destinataire = commande.get('client', {}).get('email')
        if destinataire:
            sujet = "Confirmation de votre commande | iRetailPro"
            lignes = [
                f"Bonjour {commande['client'].get('prenom', '')} {commande['client'].get('nom', '')}",
                "",
                "Merci pour votre achat chez iRetailPro. Voici le récapitulatif de votre commande:",
            ]
            for item in commande.get('items', []):
                lignes.append(f"- {item['produit']} x{item['quantite']} = {int(item['subtotal']):,} FCFA".replace(',', ' '))
            lignes.extend([
                "",
                f"Sous-total: {int(commande.get('total_ht', 0)):,} FCFA".replace(',', ' '),
                f"TVA: {int(commande.get('tva', 0)):,} FCFA".replace(',', ' '),
                f"Total TTC: {int(commande.get('total_ttc', 0)):,} FCFA".replace(',', ' '),
                "",
                "Nous vous remercions pour votre confiance.",
                "Equipe iRetailPro"
            ])
            message = "\n".join(lignes)

            # Utiliser l'adresse expéditrice depuis settings
            expediteur = getattr(settings, 'DEFAULT_FROM_EMAIL', None) or getattr(settings, 'EMAIL_HOST_USER', None)
            if expediteur:
                send_mail(
                    sujet,
                    message,
                    expediteur,
                    [destinataire],
                    fail_silently=True,
                )
            else:
                messages.info(request, "Email de confirmation non envoyé: expéditeur non configuré.")
        else:
            messages.info(request, "Email de confirmation non envoyé: aucune adresse email fournie.")
    except Exception as e:
        # Ne pas bloquer l'affichage sur erreur d'email
        messages.warning(request, f"Impossible d'envoyer l'email de confirmation: {str(e)}")

    # Nettoyage de la session
    request.session['commande_en_cours'] = None
    request.session.modified = True

    return render(request, 'karl-master/checkout-success.html', {
        'commande': commande
    })

@csrf_exempt
def karl_cart_legacy(request):
    """Vue pour la page panier du template Karl-Master"""
    panier = request.session.get('panier', {})
    items = []
    total = 0
    
    # Classe de démo pour les produits
    class ProduitDemo:
        def __init__(self, id, nom, description, prix, image_name, categorie_nom):
            self.id = id
            self.nom = nom
            self.description = description
            self.prix = prix
            self.image_name = image_name
            CategorieClass = type('Categorie', (), {'nom': categorie_nom, 'id': id})
            self.categorie = CategorieClass()
    
    # Produits de démo
    produits_demo = {
        '1': ProduitDemo(1, 'Chemise Homme Premium', 'Chemise élégante en coton premium', 79.90, 'product-1.jpg', 'Mode Homme'),
        '2': ProduitDemo(2, 'Costume Homme Classique', 'Costume 2 pièces élégant', 299.90, 'product-2.jpg', 'Mode Homme'),
        '3': ProduitDemo(3, 'Polo Homme Sport', 'Polo respirant et moderne', 59.90, 'product-3.jpg', 'Mode Homme'),
        '4': ProduitDemo(4, 'Chaussures Homme Cuir', 'Chaussures en cuir véritable', 129.90, 'product-4.jpg', 'Mode Homme'),
        '5': ProduitDemo(5, 'Robe Femme Élégante', 'Robe cocktail moderne', 149.90, 'product-5.jpg', 'Mode Femme'),
    }
    
    for product_id, quantity in panier.items():
        if product_id in produits_demo:
            produit = produits_demo[product_id]
            subtotal = produit.prix * quantity
            total += subtotal
            items.append({
                'produit': produit,
                'quantity': quantity,
                'subtotal': subtotal
            })
    
    # Calculer la TVA et le total TTC
    tva = total * 0.2
    total_ttc = total * 1.2
    
    context = {
        'items': items,
        'total': total,
        'tva': tva,
        'total_ttc': total_ttc,
        'cart_count': sum(panier.values()) if panier else 0,
    }
    return render(request, 'karl-master/cart-new.html', context)

@csrf_exempt
def add_to_cart(request):
    """Ajouter un produit au panier via AJAX"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            quantity = int(data.get('quantity', 1))
            
            panier = request.session.get('panier', {})
            panier[product_id] = panier.get(product_id, 0) + quantity
            request.session['panier'] = panier
            
            cart_count = sum(panier.values())
            
            return JsonResponse({
                'success': True,
                'message': 'Produit ajouté au panier',
                'cart_count': cart_count
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': str(e)
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

@csrf_exempt
def update_cart_quantity(request):
    """Mettre à jour la quantité d'un produit dans le panier"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            quantity = int(data.get('quantity', 1))
            
            panier = request.session.get('panier', {})
            if quantity > 0:
                panier[product_id] = quantity
            else:
                panier.pop(product_id, None)
            
            request.session['panier'] = panier
            cart_count = sum(panier.values())
            
            return JsonResponse({
                'success': True,
                'message': 'Quantité mise à jour',
                'cart_count': cart_count
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': str(e)
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

@csrf_exempt
def remove_from_cart(request):
    """Supprimer un produit du panier"""
    from django.http import JsonResponse
    import json
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = str(data.get('product_id'))
            
            panier = request.session.get('panier', {})
            panier.pop(product_id, None)
            request.session['panier'] = panier
            
            cart_count = sum(panier.values())
            
            return JsonResponse({
                'success': True,
                'message': 'Produit supprimé du panier',
                'cart_count': cart_count
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': str(e)
            })
    
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

def get_cart_count(request):
    """Obtenir le nombre d'articles dans le panier"""
    from django.http import JsonResponse
    
    panier = request.session.get('panier', {})
    cart_count = sum(panier.values())
    return JsonResponse({
        'success': True,
        'cart_count': cart_count
    })

def karl_product_detail(request, id):
    """Vue pour la page détail produit du template Karl-Master"""
    produit = get_object_or_404(Produit, id=id, actif=True)
    produits_similaires = Produit.objects.filter(
        categorie=produit.categorie, 
        actif=True
    ).exclude(id=produit.id)[:4]
    
    context = {
        'produit': produit,
        'produits_similaires': produits_similaires,
    }
    return render(request, 'core/karl_product_detail.html', context)

# ===== FIN VUES KARL-MASTER =====

@login_required
def accueil(request):
    """
    Vue pour la page d'accueil qui étend le template base.html
    """
    produits_vedettes = Produit.objects.filter(actif=True).order_by('-date_creation')[:4]
    derniers_produits = Produit.objects.filter(actif=True).order_by('-date_creation')[:8]
    categories_resume = (
        Categorie.objects
        .annotate(nb_produits=Count('produits'))
        .order_by('nom')
    )

    context = {
        'title': 'Accueil | iRetailPro',
        'produits_vedettes': produits_vedettes,
        'derniers_produits': derniers_produits,
        'categories_resume': categories_resume,
    }
    return render(request, 'core/home.html', context)

@login_required
def ajouter_au_panier(request, produit_id):
    panier = request.session.get('panier', {})
    panier[str(produit_id)] = panier.get(str(produit_id), 0) + 1
    request.session['panier'] = panier
    messages.success(request, 'Produit ajouté au panier')
    return redirect('voir_panier')

@login_required
def voir_panier(request):
    panier = request.session.get('panier', {})
    produits = Produit.objects.filter(id__in=panier.keys())
    panier_complet = []

    total = 0
    for produit in produits:
        quantite = panier[str(produit.id)]
        try:
            unit_price = produit.prix_ttc()
        except Exception:
            unit_price = (produit.prix_ht * (1 + produit.tva / 100))
        total_item = quantite * unit_price
        total += total_item
        panier_complet.append({
            'produit': produit,
            'quantite': quantite,
            'total': total_item,
        })

    tva = round(total * 0.2, 2)
    total_ttc = round(total * 1.2, 2)

    return render(request, 'core/panier.html', {
        'panier': panier_complet, 
        'total': total,
        'tva': tva,
        'total_ttc': total_ttc,
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY
    })

@login_required
def creer_checkout(request):
    panier = request.session.get('panier', {})
    if not panier:
        messages.warning(request, 'Votre panier est vide')
        return redirect('voir_panier')
        
    produits = Produit.objects.filter(id__in=panier.keys())
    
    line_items = []
    for produit in produits:
        quantite = panier[str(produit.id)]
        line_items.append({
            'price_data': {
                'currency': 'eur',
                'product_data': {'name': produit.nom},
                'unit_amount': int((produit.prix_ttc() if hasattr(produit, 'prix_ttc') else (produit.prix_ht * (1 + produit.tva / 100))) * 100),
            },
            'quantity': quantite,
        })

    success_url = request.build_absolute_uri(reverse('success'))
    cancel_url = request.build_absolute_uri(reverse('voir_panier'))

    try:
        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=line_items,
            mode='payment',
            success_url=success_url,
            cancel_url=cancel_url,
        )
        return redirect(session.url, code=303)
    except Exception as e:
        messages.error(request, 'Une erreur est survenue lors de la création de la session de paiement')
        return redirect('voir_panier')

@login_required
def success_view(request):
    session_id = request.GET.get('session_id')
    if not session_id:
        messages.error(request, 'Session de paiement invalide')
        return redirect('accueil')

    try:
        # Récupérer la session Stripe
        session = stripe.checkout.Session.retrieve(session_id)
        
        # Vérifier si la commande existe déjà
        try:
            commande = Commande.objects.get(numero=session_id)
            messages.info(request, 'Cette commande a déjà été traitée')
            return redirect('detail_commande', commande_id=commande.id)
        except Commande.DoesNotExist:
            pass

        # Créer la commande
        commande = Commande.objects.create(
            statut='en_attente',
            montant_total=session.amount_total / 100,
            notes=f"Stripe session {session_id}",
        )

        # Créer le paiement
        paiement = Paiement.objects.create(
            commande=commande,
            montant=session.amount_total / 100,
            methode='stripe',
            reference=session.payment_intent,
            statut='en_attente'
        )

        # Traiter les articles du panier
        panier = request.session.get('panier', {})
        produits = Produit.objects.filter(id__in=panier.keys())
        
        for produit in produits:
            quantite = panier[str(produit.id)]
            
            # Vérifier le stock
            if getattr(produit, 'stock_actuel', 0) < quantite:
                commande.delete()  # Supprimer la commande si stock insuffisant
                messages.error(request, f'Stock insuffisant pour {produit.nom}')
                return redirect('voir_panier')
            
            # Créer l'article de commande
            CommandeItem.objects.create(
                commande=commande,
                produit=produit,
                quantite=quantite,
                prix_unitaire=(produit.prix_ttc() if hasattr(produit, 'prix_ttc') else (produit.prix_ht * (1 + produit.tva / 100)))
            )
            
            # Mettre à jour le stock
            produit.stock_actuel = max(0, (getattr(produit, 'stock_actuel', 0) - quantite))
            produit.save()
            
            # Vérifier l'alerte de stock
            if hasattr(produit, 'stock_info') and produit.stock_actuel <= produit.stock_info.seuil_alerte:
                # Envoyer une notification aux administrateurs
                for admin in User.objects.filter(is_staff=True):
                    envoyer_notification(
                        utilisateur=admin,
                        message=f"Stock bas pour {produit.nom} : {produit.stock_actuel} unités restantes",
                        titre="Alerte Stock",
                        lien=request.build_absolute_uri(reverse('admin:core_produit_change', args=[produit.id]))
                    )

        # Vider le panier
        request.session['panier'] = {}
        
        # Envoyer une notification au client
        envoyer_notification(
            utilisateur=request.user,
            message=f"Votre commande #{commande.id} a été enregistrée avec succès. Montant total : {commande.montant_total}€",
            titre="Commande confirmée",
            lien=request.build_absolute_uri(reverse('detail_commande', args=[commande.id]))
        )
        
        messages.success(request, 'Votre commande a été enregistrée avec succès')
        
        return render(request, 'core/success.html', {
            'commande': commande,
            'paiement': paiement
        })
        
    except stripe.error.StripeError as e:
        messages.error(request, f'Erreur lors du traitement du paiement : {str(e)}')
        return redirect('voir_panier')
    except Exception as e:
        messages.error(request, 'Une erreur est survenue lors du traitement de votre commande')
        return redirect('accueil')

@login_required
def mes_commandes(request):
    commandes = request.user.commandes.all().order_by('-date_commande')
    return render(request, 'core/mes_commandes.html', {'commandes': commandes})

def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Votre compte a été créé avec succès !')
            return redirect('core:dashboard')
    else:
        form = RegistrationForm()
    
    context = {
        'form': form,
        'title': 'Créer un compte | iRetailPro'
    }
    return render(request, 'core/register.html', context)

@csrf_exempt
@require_POST
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META['HTTP_STRIPE_SIGNATURE']
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError as e:
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError as e:
        return HttpResponse(status=400)
    
    # Gérer les événements Stripe
    if event['type'] == 'customer.subscription.created':
        handle_subscription_created(event)
    elif event['type'] == 'customer.subscription.updated':
        handle_subscription_updated(event)
    elif event['type'] == 'customer.subscription.deleted':
        handle_subscription_deleted(event)
    elif event['type'] == 'invoice.paid':
        handle_invoice_paid(event)
    elif event['type'] == 'invoice.payment_failed':
        handle_invoice_payment_failed(event)
    
    return HttpResponse(status=200)

def handle_subscription_created(event):
    subscription = event['data']['object']
    try:
        abonnement = Abonnement.objects.get(stripe_subscription_id=subscription.id)
        abonnement.mettre_a_jour_statut(subscription.status)
    except Abonnement.DoesNotExist:
        pass

def handle_subscription_updated(event):
    subscription = event['data']['object']
    try:
        abonnement = Abonnement.objects.get(stripe_subscription_id=subscription.id)
        abonnement.mettre_a_jour_statut(subscription.status)
    except Abonnement.DoesNotExist:
        pass

def handle_subscription_deleted(event):
    subscription = event['data']['object']
    try:
        abonnement = Abonnement.objects.get(stripe_subscription_id=subscription.id)
        abonnement.statut = 'annule'
        abonnement.save()
    except Abonnement.DoesNotExist:
        pass

def handle_invoice_paid(event):
    invoice = event['data']['object']
    try:
        abonnement = Abonnement.objects.get(stripe_subscription_id=invoice.subscription)
        abonnement.statut = 'actif'
        abonnement.date_debut = timezone.now()
        abonnement.date_fin = timezone.now() + timezone.timedelta(days=30 if abonnement.plan.periode == 'monthly' else 365)
        abonnement.save()
    except Abonnement.DoesNotExist:
        pass

def handle_invoice_payment_failed(event):
    invoice = event['data']['object']
    try:
        abonnement = Abonnement.objects.get(stripe_subscription_id=invoice.subscription)
        abonnement.statut = 'inactif'
        abonnement.save()
    except Abonnement.DoesNotExist:
        pass

@login_required
def detail_commande(request, commande_id):
    commande = get_object_or_404(Commande, id=commande_id, utilisateur=request.user)
    return render(request, 'core/detail_commande.html', {'commande': commande})

@login_required
def notifications(request):
    notifications = Notification.objects.filter(utilisateur=request.user).order_by('-date_creation')
    return render(request, 'core/notifications.html', {'notifications': notifications})

@login_required
@require_POST
def marquer_notifications_lues(request):
    Notification.objects.filter(utilisateur=request.user, lu=False).update(lu=True)
    messages.success(request, 'Toutes vos notifications ont été marquées comme lues.')
    return redirect('notifications')

def envoyer_notification(utilisateur, message, titre=None, lien=None, envoyer_email=True):
    # Créer la notification dans la base de données
    notification = Notification.objects.create(
        utilisateur=utilisateur,
        message=message
    )
    
    # Envoyer l'email si demandé
    if envoyer_email and utilisateur.email:
        context = {
            'titre': titre or 'Nouvelle notification',
            'message': message,
            'lien': lien
        }
        html_message = render_to_string('core/emails/notification.html', context)
        
        send_mail(
            subject=titre or 'Nouvelle notification - iRetailPro',
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[utilisateur.email],
            html_message=html_message
        )
    
    return notification

@vendeur_required
def dashboard(request):
    from django.db.models import Count, Sum, Q
    from django.utils import timezone
    from datetime import datetime, timedelta
    
    # Calculer les statistiques
    today = timezone.now().date()
    last_30_days = today - timedelta(days=30)
    last_7_days = today - timedelta(days=7)
    
    # Statistiques des commandes
    total_commandes = Commande.objects.count()
    commandes_aujourd_hui = Commande.objects.filter(date_commande__date=today).count()
    commandes_30_jours = Commande.objects.filter(date_commande__date__gte=last_30_days).count()
    
    # Chiffre d'affaires
    ca_total = Commande.objects.filter(statut='livree').aggregate(
        total=Sum('montant_total'))['total'] or 0
    ca_30_jours = Commande.objects.filter(
        statut='livree', 
        date_commande__date__gte=last_30_days
    ).aggregate(total=Sum('montant_total'))['total'] or 0
    
    # Statistiques des produits
    total_produits = Produit.objects.count()
    produits_stock_faible = Produit.objects.filter(stock_actuel__lt=10).count()
    
    # Statistiques des clients
    total_clients = User.objects.filter(is_staff=False).count()
    nouveaux_clients_7j = User.objects.filter(
        is_staff=False,
        date_joined__date__gte=last_7_days
    ).count()
    
    # Commandes par statut
    commandes_en_attente = Commande.objects.filter(statut='en_attente').count()
    commandes_en_cours = Commande.objects.filter(statut='en_cours').count()
    commandes_livrees = Commande.objects.filter(statut='livree').count()
    
    # Top 5 des produits les plus vendus
    top_produits = CommandeItem.objects.values('produit__nom').annotate(
        total_vendu=Sum('quantite')
    ).order_by('-total_vendu')[:5]
    
    # Évolution des ventes sur 7 jours
    ventes_7_jours = []
    for i in range(7):
        date = today - timedelta(days=i)
        ventes_jour = Commande.objects.filter(
            date_commande__date=date,
            statut='livree'
        ).aggregate(total=Sum('montant_total'))['total'] or 0
        ventes_7_jours.append({
            'date': date.strftime('%d/%m'),
            'montant': float(ventes_jour)
        })
    ventes_7_jours.reverse()
    
    # Convertir en JSON pour JavaScript
    import json
    ventes_7_jours_json = json.dumps(ventes_7_jours)
    
    context = {
        'title': 'Tableau de bord | iRetailPro',
        'total_commandes': total_commandes,
        'commandes_aujourd_hui': commandes_aujourd_hui,
        'commandes_30_jours': commandes_30_jours,
        'ca_total': ca_total,
        'ca_30_jours': ca_30_jours,
        'total_produits': total_produits,
        'produits_stock_faible': produits_stock_faible,
        'total_clients': total_clients,
        'nouveaux_clients_7j': nouveaux_clients_7j,
        'commandes_en_attente': commandes_en_attente,
        'commandes_en_cours': commandes_en_cours,
        'commandes_livrees': commandes_livrees,
        'top_produits': top_produits,
        'ventes_7_jours': ventes_7_jours,
        'ventes_7_jours_json': ventes_7_jours_json,
    }
    return render(request, 'core/dashboard.html', context)

@login_required
def liste_plans(request):
    plans = Plan.objects.filter(actif=True)
    return render(request, 'core/liste_plans.html', {
        'plans': plans,
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY
    })

@login_required
def promotions_list(request):
    """Liste des promotions"""
    promotions = Promotion.objects.all().order_by('-date_creation')
    
    # Statistiques
    promotions_actives = promotions.filter(statut='active').count()
    promotions_planifiees = promotions.filter(statut='planifiee').count()
    promotions_terminees = promotions.filter(statut='terminee').count()
    
    context = {
        'promotions': promotions,
        'promotions_actives': promotions_actives,
        'promotions_planifiees': promotions_planifiees,
        'promotions_terminees': promotions_terminees,
        'title': 'Gestion des Promotions | iRetailPro'
    }
    return render(request, 'core/promotions_list.html', context)

@login_required
def promotion_create(request):
    """Créer une nouvelle promotion"""
    if request.method == 'POST':
        # Récupérer les données du formulaire
        nom = request.POST.get('nom')
        description = request.POST.get('description')
        type_promo = request.POST.get('type')
        valeur = request.POST.get('valeur')
        date_debut = request.POST.get('date_debut')
        date_fin = request.POST.get('date_fin')
        code_promo = request.POST.get('code_promo', '')
        montant_minimum = request.POST.get('montant_minimum', 0)
        montant_maximum = request.POST.get('montant_maximum', None)
        nombre_utilisations_max = request.POST.get('nombre_utilisations_max', None)
        
        # Validation
        errors = []
        if not nom:
            errors.append("Le nom est requis")
        if not description:
            errors.append("La description est requise")
        if not type_promo:
            errors.append("Le type de promotion est requis")
        if not valeur:
            errors.append("La valeur est requise")
        if not date_debut:
            errors.append("La date de début est requise")
        if not date_fin:
            errors.append("La date de fin est requise")
            
        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            try:
                # Créer la promotion
                promotion = Promotion.objects.create(
                    nom=nom,
                    description=description,
                    type=type_promo,
                    valeur=Decimal(valeur),
                    date_debut=date_debut,
                    date_fin=date_fin,
                    code_promo=code_promo,
                    montant_minimum=Decimal(montant_minimum) if montant_minimum else 0,
                    montant_maximum=Decimal(montant_maximum) if montant_maximum else None,
                    nombre_utilisations_max=int(nombre_utilisations_max) if nombre_utilisations_max else None,
                    statut='planifiee'
                )
                
                messages.success(request, f"Promotion '{nom}' créée avec succès!")
                return redirect('core:promotions_list')
                
            except Exception as e:
                messages.error(request, f"Erreur lors de la création: {str(e)}")
    
    # GET - afficher le formulaire
    produits = Produit.objects.all()
    context = {
        'produits': produits,
        'title': 'Créer une Promotion | iRetailPro'
    }
    return render(request, 'core/promotion_create.html', context)

@login_required
def promotion_edit(request, promotion_id):
    """Modifier une promotion"""
    try:
        promotion = Promotion.objects.get(id=promotion_id)
    except Promotion.DoesNotExist:
        messages.error(request, "Promotion non trouvée")
        return redirect('core:promotions_list')
    
    if request.method == 'POST':
        # Récupérer les données du formulaire
        promotion.nom = request.POST.get('nom', promotion.nom)
        promotion.description = request.POST.get('description', promotion.description)
        promotion.type = request.POST.get('type', promotion.type)
        promotion.valeur = Decimal(request.POST.get('valeur', promotion.valeur))
        promotion.date_debut = request.POST.get('date_debut', promotion.date_debut)
        promotion.date_fin = request.POST.get('date_fin', promotion.date_fin)
        promotion.code_promo = request.POST.get('code_promo', promotion.code_promo)
        promotion.montant_minimum = Decimal(request.POST.get('montant_minimum', promotion.montant_minimum))
        promotion.statut = request.POST.get('statut', promotion.statut)
        
        montant_maximum = request.POST.get('montant_maximum')
        if montant_maximum:
            promotion.montant_maximum = Decimal(montant_maximum)
        
        nombre_utilisations_max = request.POST.get('nombre_utilisations_max')
        if nombre_utilisations_max:
            promotion.nombre_utilisations_max = int(nombre_utilisations_max)
        
        try:
            promotion.save()
            messages.success(request, f"Promotion '{promotion.nom}' modifiée avec succès!")
            return redirect('core:promotions_list')
        except Exception as e:
            messages.error(request, f"Erreur lors de la modification: {str(e)}")
    
    # GET - afficher le formulaire
    produits = Produit.objects.all()
    context = {
        'promotion': promotion,
        'produits': produits,
        'title': f'Modifier {promotion.nom} | iRetailPro'
    }
    return render(request, 'core/promotion_edit.html', context)

@login_required
def promotion_delete(request, promotion_id):
    """Supprimer une promotion"""
    try:
        promotion = Promotion.objects.get(id=promotion_id)
        nom = promotion.nom
        promotion.delete()
        messages.success(request, f"Promotion '{nom}' supprimée avec succès!")
    except Promotion.DoesNotExist:
        messages.error(request, "Promotion non trouvée")
    except Exception as e:
        messages.error(request, f"Erreur lors de la suppression: {str(e)}")
    
    return redirect('core:promotions_list')

@login_required
def promotion_toggle_status(request, promotion_id):
    """Activer/désactiver une promotion"""
    try:
        promotion = Promotion.objects.get(id=promotion_id)
        if promotion.statut == 'active':
            promotion.statut = 'inactive'
            messages.success(request, f"Promotion '{promotion.nom}' désactivée")
        elif promotion.statut == 'inactive':
            promotion.statut = 'active'
            messages.success(request, f"Promotion '{promotion.nom}' activée")
        elif promotion.statut == 'planifiee':
            promotion.statut = 'active'
            messages.success(request, f"Promotion '{promotion.nom}' activée")
        
        promotion.save()
    except Promotion.DoesNotExist:
        messages.error(request, "Promotion non trouvée")
    except Exception as e:
        messages.error(request, f"Erreur: {str(e)}")
    
    return redirect('core:promotions_list')

@login_required
def notifications_list(request):
    """Liste des notifications"""
    notifications = Notification.objects.filter(utilisateur=request.user).order_by('-date_creation')
    
    # Marquer comme lues si demandé
    if request.GET.get('mark_read'):
        notifications.filter(lu=False).update(lu=True)
        messages.success(request, "Toutes les notifications ont été marquées comme lues")
        return redirect('core:notifications_list')
    
    # Statistiques
    non_lues = notifications.filter(lu=False).count()
    total = notifications.count()
    
    context = {
        'notifications': notifications[:50],  # Limiter à 50 notifications
        'non_lues': non_lues,
        'total': total,
        'title': 'Notifications | iRetailPro'
    }
    return render(request, 'core/notifications_list.html', context)

@login_required
def notification_mark_read(request, notification_id):
    """Marquer une notification comme lue"""
    try:
        notification = Notification.objects.get(id=notification_id, utilisateur=request.user)
        notification.lu = True
        notification.save()
        
        # Rediriger vers le lien si présent
        if notification.lien:
            return redirect(notification.lien)
    except Notification.DoesNotExist:
        messages.error(request, "Notification non trouvée")
    
    return redirect('core:notifications_list')

@login_required
def notification_delete(request, notification_id):
    """Supprimer une notification"""
    try:
        notification = Notification.objects.get(id=notification_id, utilisateur=request.user)
        notification.delete()
        messages.success(request, "Notification supprimée")
    except Notification.DoesNotExist:
        messages.error(request, "Notification non trouvée")
    
    return redirect('core:notifications_list')

@login_required
def create_system_notification(request):
    """Créer une notification système (admin seulement)"""
    if not request.user.is_staff:
        messages.error(request, "Accès non autorisé")
        return redirect('core:dashboard')
    
    if request.method == 'POST':
        titre = request.POST.get('titre')
        message = request.POST.get('message')
        type_notif = request.POST.get('type', 'commande')
        destinataires = request.POST.get('destinataires', 'all')
        
        if not titre or not message:
            messages.error(request, "Le titre et le message sont requis")
        else:
            # Déterminer les destinataires
            if destinataires == 'all':
                users = User.objects.filter(is_active=True)
            elif destinataires == 'staff':
                users = User.objects.filter(is_staff=True, is_active=True)
            elif destinataires == 'clients':
                users = User.objects.filter(is_staff=False, is_active=True)
            else:
                users = User.objects.filter(is_active=True)
            
            # Créer les notifications
            notifications_created = 0
            for user in users:
                Notification.objects.create(
                    utilisateur=user,
                    type=type_notif,
                    titre=titre,
                    message=message
                )
                notifications_created += 1
            
            messages.success(request, f"{notifications_created} notifications créées avec succès!")
            return redirect('core:notifications_list')
    
    context = {
        'title': 'Créer une Notification Système | iRetailPro'
    }
    return render(request, 'core/create_system_notification.html', {
        'users': User.objects.all()
    })

# ==================== GESTION DES PRODUITS E-COMMERCE ====================

@login_required
@admin_required
def produits_management(request):
    """Gestion des produits pour l'e-commerce"""
    # Filtres
    search = request.GET.get('search', '')
    statut = request.GET.get('statut', '')
    stock_filter = request.GET.get('stock', '')
    
    # Query de base
    produits = Produit.objects.all()
    
    # Appliquer les filtres
    if search:
        produits = produits.filter(
            Q(nom__icontains=search) | 
            Q(code__icontains=search) | 
            Q(description__icontains=search)
        )
    
    if statut == 'actif':
        produits = produits.filter(actif=True)
    elif statut == 'inactif':
        produits = produits.filter(actif=False)
    
    if stock_filter == 'faible':
        produits = produits.filter(stock_actuel__lte=10)
    elif stock_filter == 'rupture':
        produits = produits.filter(stock_actuel=0)
    
    # Pagination
    paginator = Paginator(produits.order_by('-date_creation'), 20)
    page_number = request.GET.get('page')
    produits_page = paginator.get_page(page_number)
    
    # Statistiques
    total_produits = Produit.objects.count()
    produits_actifs = Produit.objects.filter(actif=True).count()
    produits_inactifs = Produit.objects.filter(actif=False).count()
    stock_faible = Produit.objects.filter(stock_actuel__lte=10).count()
    
    context = {
        'produits': produits_page,
        'total_produits': total_produits,
        'produits_actifs': produits_actifs,
        'produits_inactifs': produits_inactifs,
        'stock_faible': stock_faible,
    }
    
    return render(request, 'core/produits_management.html', context)

@login_required
def produit_add(request):
    """Ajouter un nouveau produit"""
    # Temporairement permettre l'accès à tous les utilisateurs connectés pour le test
    # TODO: Remettre la vérification admin après création du compte admin
    if not request.user.is_authenticated:
        messages.error(request, "Vous devez être connecté.")
        return redirect('login')
    
    if request.method == 'POST':
        try:
            # Récupérer les données du formulaire
            code = request.POST.get('code')
            nom = request.POST.get('nom')
            description = request.POST.get('description', '')
            prix_ht = request.POST.get('prix_ht')
            tva = request.POST.get('tva', '20.00')
            stock_actuel = request.POST.get('stock_actuel', '0')
            unite = request.POST.get('unite', 'unite')
            actif = request.POST.get('actif') == 'on'
            image = request.FILES.get('image')
            
            print(f"DEBUG - Données reçues: code={code}, nom={nom}, prix_ht={prix_ht}")
            
            # Validation
            if not code or not nom or not prix_ht:
                messages.error(request, 'Les champs Code, Nom et Prix HT sont obligatoires.')
                return render(request, 'core/produit_add.html')
            
            # Vérifier l'unicité du code
            if Produit.objects.filter(code=code).exists():
                messages.error(request, 'Ce code produit existe déjà.')
                return render(request, 'core/produit_add.html')
            
            # Créer le produit
            produit = Produit.objects.create(
                code=code,
                nom=nom,
                description=description,
                prix_ht=float(prix_ht),
                tva=float(tva),
                stock_actuel=int(stock_actuel),
                unite=unite,
                actif=actif,
                image=image
            )
            
            print(f"DEBUG - Produit créé: {produit.id} - {produit.nom}")
            
            # Générer le QR code
            try:
                produit.generer_qr_code()
            except Exception as qr_error:
                print(f"Erreur QR code: {qr_error}")
            
            messages.success(request, f'Produit "{nom}" créé avec succès! Il apparaîtra maintenant dans la boutique e-commerce.')
            return redirect('core:products_management')
            
        except Exception as e:
            print(f"DEBUG - Erreur création produit: {str(e)}")
            messages.error(request, f'Erreur lors de la création du produit: {str(e)}')
            return render(request, 'core/produit_add.html')
    
    return render(request, 'core/produit_add.html')

@login_required
@admin_required
def produit_detail(request, pk):
    """Détail d'un produit"""
    produit = get_object_or_404(Produit, pk=pk)
    
    # Statistiques du produit
    ventes_total = CommandeItem.objects.filter(
        produit=produit,
        commande__statut='livree'
    ).aggregate(total=Sum('quantite'))['total'] or 0
    
    ca_total = CommandeItem.objects.filter(
        produit=produit,
        commande__statut='livree'
    ).aggregate(total=Sum('prix_unitaire'))['total'] or 0
    
    context = {
        'produit': produit,
        'ventes_total': ventes_total,
        'ca_total': ca_total,
    }
    
    return render(request, 'core/produit_detail.html', context)

@login_required
def produit_edit(request, pk):
    """Modifier un produit"""
    produit = get_object_or_404(Produit, pk=pk)
    
    if request.method == 'POST':
        try:
            # Mise à jour des champs
            produit.code = (request.POST.get('code') or '').strip()
            produit.nom = (request.POST.get('nom') or '').strip()
            produit.description = request.POST.get('description', '')
            produit.prix_ht = float(request.POST.get('prix_ht') or produit.prix_ht)
            produit.tva = float(request.POST.get('tva', produit.tva))
            produit.stock_actuel = int(request.POST.get('stock_actuel', produit.stock_actuel))
            produit.unite = request.POST.get('unite', produit.unite)
            produit.actif = request.POST.get('actif') == 'on'
            categorie_id = request.POST.get('categorie')
            if categorie_id:
                try:
                    produit.categorie = Categorie.objects.get(id=categorie_id)
                except Categorie.DoesNotExist:
                    produit.categorie = None
            else:
                produit.categorie = None
            
            # Gestion de l'image
            if 'image' in request.FILES:
                produit.image = request.FILES['image']
            
            produit.save()
            
            messages.success(request, f'Produit "{produit.nom}" modifié avec succès!')
            return redirect('core:products_management')
            
        except Exception as e:
            messages.error(request, f'Erreur lors de la modification: {str(e)}')
    
    context = {
        'produit': produit,
        'categories': Categorie.objects.all().order_by('nom'),
    }
    
    return render(request, 'core/produit_edit.html', context)

@login_required
def produit_delete(request, pk):
    """Supprimer un produit"""
    produit = get_object_or_404(Produit, pk=pk)
    
    if request.method == 'POST':
        nom = produit.nom
        produit.delete()
        messages.success(request, f'Produit "{nom}" supprimé avec succès!')
        return redirect('core:products_management')
    
    return render(request, 'core/produit_delete.html', {'produit': produit})

@login_required
def produit_toggle_status(request, pk):
    """Activer/Désactiver un produit"""
    produit = get_object_or_404(Produit, pk=pk)
    produit.actif = not produit.actif
    produit.save()
    
    statut = 'activé' if produit.actif else 'désactivé'
    messages.success(request, f'Produit "{produit.nom}" {statut} avec succès!')
    
    return redirect('core:products_management')

@login_required
@admin_required
@require_POST
def sync_ecommerce(request):
    """Synchroniser les données avec le site e-commerce"""
    try:
        # Ici on peut ajouter la logique de synchronisation
        # Par exemple, mettre à jour les caches, régénérer les index, etc.
        
        # Pour l'instant, on simule une synchronisation réussie
        return JsonResponse({
            'success': True,
            'message': 'Synchronisation réussie'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })

@login_required
def rapports_ventes(request):
    """Rapports de ventes détaillés"""
    from django.db.models import Count, Sum, Q, Avg
    from datetime import datetime, timedelta
    
    # Paramètres de filtrage
    periode = request.GET.get('periode', '30')  # 7, 30, 90, 365 jours
    date_debut = request.GET.get('date_debut')
    date_fin = request.GET.get('date_fin')
    
    # Calculer les dates
    today = timezone.now().date()
    if date_debut and date_fin:
        debut = datetime.strptime(date_debut, '%Y-%m-%d').date()
        fin = datetime.strptime(date_fin, '%Y-%m-%d').date()
    else:
        fin = today
        debut = today - timedelta(days=int(periode))
    
    # Commandes dans la période
    commandes = Commande.objects.filter(
        date_commande__date__gte=debut,
        date_commande__date__lte=fin
    )
    
    # Statistiques générales
    total_commandes = commandes.count()
    total_ca = commandes.filter(statut='livree').aggregate(Sum('montant_total'))['montant_total__sum'] or 0
    panier_moyen = commandes.filter(statut='livree').aggregate(Avg('montant_total'))['montant_total__avg'] or 0
    try:
        ca_par_commande = (total_ca / total_commandes) if total_commandes else 0
    except Exception:
        ca_par_commande = 0
    
    # Commandes par statut
    commandes_par_statut_qs = commandes.values('statut').annotate(
        count=Count('id'),
        montant=Sum('montant_total')
    ).order_by('statut')
    # Convertir en liste et calculer un pourcentage pour le template
    commandes_par_statut = []
    for row in commandes_par_statut_qs:
        cnt = int(row['count'] or 0)
        percent = 0
        if total_commandes:
            try:
                percent = int(round((cnt * 100.0) / float(total_commandes)))
            except Exception:
                percent = 0
        commandes_par_statut.append({
            'statut': row['statut'],
            'count': cnt,
            'montant': row['montant'] or 0,
            'percent': percent,
        })
    
    # Top produits vendus
    top_produits = CommandeItem.objects.filter(
        commande__date_commande__date__gte=debut,
        commande__date_commande__date__lte=fin,
        commande__statut='livree'
    ).values('produit__nom').annotate(
        quantite_vendue=Sum('quantite'),
        ca_produit=Sum('prix_unitaire')
    ).order_by('-quantite_vendue')[:10]
    
    # Évolution quotidienne des ventes
    ventes_quotidiennes = []
    current_date = debut
    while current_date <= fin:
        ventes_jour = commandes.filter(
            date_commande__date=current_date,
            statut='livree'
        ).aggregate(
            nb_commandes=Count('id'),
            ca_jour=Sum('montant_total')
        )
        
        ventes_quotidiennes.append({
            'date': current_date.strftime('%d/%m'),
            'nb_commandes': ventes_jour['nb_commandes'] or 0,
            'ca_jour': float(ventes_jour['ca_jour'] or 0)
        })
        current_date += timedelta(days=1)
    
    # Clients les plus actifs (basé sur Commande.client -> Client.related_name='commandes')
    top_clients = Client.objects.filter(
        commandes__date_commande__date__gte=debut,
        commandes__date_commande__date__lte=fin,
        commandes__statut='livree'
    ).annotate(
        nb_commandes=Count('commandes'),
        ca_client=Sum('commandes__montant_total')
    ).order_by('-ca_client')[:10]
    
    # Conversion JSON pour les graphiques
    import json
    ventes_quotidiennes_json = json.dumps(ventes_quotidiennes)
    
    context = {
        'title': 'Rapports de Ventes | iRetailPro',
        'periode': periode,
        'date_debut': debut,
        'date_fin': fin,
        'total_commandes': total_commandes,
        'total_ca': total_ca,
        'panier_moyen': panier_moyen,
        'commandes_par_statut': commandes_par_statut,
        'top_produits': top_produits,
        'top_clients': top_clients,
        'ventes_quotidiennes': ventes_quotidiennes,
        'ventes_quotidiennes_json': ventes_quotidiennes_json,
        'ca_par_commande': ca_par_commande,
    }
    return render(request, 'core/rapports_ventes.html', context)

@login_required
def export_rapport_excel(request):
    """Exporter le rapport de ventes en Excel"""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from django.http import HttpResponse
    from datetime import datetime, timedelta
    
    # Paramètres
    periode = request.GET.get('periode', '30')
    today = timezone.now().date()
    debut = today - timedelta(days=int(periode))
    fin = today
    
    # Créer le workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rapport de Ventes"
    
    # Styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    
    # En-têtes
    headers = ['Date', 'Numéro Commande', 'Client', 'Statut', 'Montant HT', 'TVA', 'Montant TTC']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
    
    # Données
    commandes = Commande.objects.filter(
        date_commande__date__gte=debut,
        date_commande__date__lte=fin
    ).order_by('-date_commande')
    
    for row, commande in enumerate(commandes, 2):
        ws.cell(row=row, column=1, value=commande.date_commande.strftime('%d/%m/%Y'))
        ws.cell(row=row, column=2, value=commande.numero)
        ws.cell(row=row, column=3, value=commande.client.username)
        ws.cell(row=row, column=4, value=commande.get_statut_display())
        ws.cell(row=row, column=5, value=float(commande.montant_ht))
        ws.cell(row=row, column=6, value=float(commande.tva))
        ws.cell(row=row, column=7, value=float(commande.montant_total))
    
    # Ajuster les largeurs de colonnes
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Préparer la réponse
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="rapport_ventes_{debut}_{fin}.xlsx"'
    
    wb.save(response)
    return response

@login_required
def export_rapport_pdf(request):
    """Exporter le rapport de ventes en PDF"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from django.http import HttpResponse
    from datetime import datetime, timedelta
    import io
    
    # Paramètres
    periode = request.GET.get('periode', '30')
    today = timezone.now().date()
    debut = today - timedelta(days=int(periode))
    fin = today
    
    # Créer le PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=30,
        alignment=1  # Center
    )
    
    # Titre
    title = Paragraph(f"Rapport de Ventes<br/>Du {debut.strftime('%d/%m/%Y')} au {fin.strftime('%d/%m/%Y')}", title_style)
    elements.append(title)
    elements.append(Spacer(1, 12))
    
    # Statistiques générales
    commandes = Commande.objects.filter(
        date_commande__date__gte=debut,
        date_commande__date__lte=fin
    )
    
    total_commandes = commandes.count()
    total_ca = commandes.filter(statut='livree').aggregate(Sum('montant_total'))['montant_total__sum'] or 0
    
    stats_data = [
        ['Statistiques Générales', ''],
        ['Nombre total de commandes', str(total_commandes)],
        ['Chiffre d\'affaires', f'{total_ca:,.0f} FCFA'],
        ['Panier moyen', f'{total_ca/max(total_commandes, 1):,.0f} FCFA'],
    ]
    
    stats_table = Table(stats_data, colWidths=[3*inch, 2*inch])
    stats_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    elements.append(stats_table)
    elements.append(Spacer(1, 20))
    
    # Tableau des commandes
    commandes_data = [['Date', 'N° Commande', 'Client', 'Statut', 'Montant']]
    
    for commande in commandes.order_by('-date_commande')[:20]:  # Limiter à 20 commandes
        commandes_data.append([
            commande.date_commande.strftime('%d/%m/%Y'),
            commande.numero,
            commande.client.username[:15],  # Limiter la longueur
            commande.get_statut_display(),
            f'{commande.montant_total:,.0f} FCFA'
        ])
    
    commandes_table = Table(commandes_data, colWidths=[1*inch, 1.5*inch, 1.5*inch, 1*inch, 1.5*inch])
    commandes_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
    ]))
    
    elements.append(Paragraph("Détail des Commandes (20 dernières)", styles['Heading2']))
    elements.append(Spacer(1, 12))
    elements.append(commandes_table)
    
    # Générer le PDF
    doc.build(elements)
    
    # Préparer la réponse
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="rapport_ventes_{debut}_{fin}.pdf"'
    
    return response

@login_required
def souscrire_plan(request, plan_id):
    plan = get_object_or_404(Plan, id=plan_id, actif=True)
    
    # Vérifier si l'utilisateur a déjà un abonnement actif
    if hasattr(request.user, 'abonnement') and request.user.abonnement.est_actif():
        messages.warning(request, 'Vous avez déjà un abonnement actif.')
        return redirect('liste_plans')
    
    # Créer ou récupérer l'abonnement
    abonnement, created = Abonnement.objects.get_or_create(
        utilisateur=request.user,
        defaults={'plan': plan}
    )
    
    try:
        # Créer l'abonnement Stripe
        subscription = abonnement.creer_abonnement_stripe()
        
        # Préparer les données pour le template
        client_secret = subscription.latest_invoice.payment_intent.client_secret
        
        return render(request, 'core/confirmation_abonnement.html', {
            'plan': plan,
            'client_secret': client_secret,
            'stripe_public_key': settings.STRIPE_PUBLIC_KEY
        })
        
    except stripe.error.StripeError as e:
        messages.error(request, f"Une erreur est survenue : {str(e)}")
        return redirect('liste_plans')

@login_required
def gerer_abonnement(request):
    if not hasattr(request.user, 'abonnement'):
        messages.warning(request, 'Vous n\'avez pas d\'abonnement actif.')
        return redirect('liste_plans')
    
    abonnement = request.user.abonnement
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'annuler':
            try:
                abonnement.annuler_abonnement()
                messages.success(request, 'Votre abonnement a été annulé avec succès.')
            except stripe.error.StripeError as e:
                messages.error(request, f"Une erreur est survenue : {str(e)}")
    
    return render(request, 'core/gerer_abonnement.html', {
        'abonnement': abonnement
    })

@login_required
def liste_factures(request):
    factures = request.user.commandes.all().order_by('-date_commande')
    return render(request, 'core/liste_factures.html', {'factures': factures})

@login_required
def telecharger_facture(request, facture_id):
    facture = get_object_or_404(Facture, id=facture_id, commande__utilisateur=request.user)
    
    if not facture.fichier_pdf:
        # Générer le PDF si nécessaire
        generer_facture_pdf(facture)
    
    response = FileResponse(facture.fichier_pdf, as_attachment=True)
    response['Content-Disposition'] = f'attachment; filename="facture_{facture.numero}.pdf"'
    return response

def generer_facture_pdf(facture):
    """Génère le PDF de la facture"""
    # Rendre le template HTML
    html_string = render_to_string('core/facture_pdf.html', {
        'facture': facture,
        'commande': facture.commande,
        'client': facture.commande.utilisateur,
        'items': facture.commande.items.all(),
        'societe': {
            'nom': 'iRetailPro',
            'adresse': '123 Rue du Commerce',
            'ville': '75001 Paris',
            'pays': 'France',
            'siret': '123 456 789 00000',
            'email': 'contact@iretailpro.com',
            'telephone': '+33 1 23 45 67 89'
        }
    })
    
    # Créer le dossier factures s'il n'existe pas
    os.makedirs('media/factures', exist_ok=True)
    
    # Générer le PDF
    pdf_path = f'media/factures/facture_{facture.numero}.pdf'
    
    # Convertir HTML en PDF
    with open(pdf_path, 'wb') as output_file:
        pisa_status = pisa.CreatePDF(
            html_string,
            dest=output_file
        )
    
    if pisa_status.err:
        raise Exception('Erreur lors de la génération du PDF')
    
    # Mettre à jour le champ fichier_pdf
    facture.fichier_pdf = f'factures/facture_{facture.numero}.pdf'
    facture.save()
    
    # Envoyer par email
    facture.envoyer_par_email()
    
    return pdf_path

@login_required
def reenvoyer_facture(request, facture_id):
    facture = get_object_or_404(Facture, id=facture_id, commande__utilisateur=request.user)
    
    if not facture.fichier_pdf:
        generer_facture_pdf(facture)
    else:
        facture.envoyer_par_email()
    
    messages.success(request, f'La facture {facture.numero} a été renvoyée par email.')
    return redirect('liste_factures')

def get_client_ip(request):
    """Récupère l'adresse IP du client"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

class CustomLoginView(auth_views.LoginView):
    template_name = 'core/login.html'

    def form_valid(self, form):
        user = form.get_user()
        ip_address = get_client_ip(self.request)
        
        # Vérifier si le compte est verrouillé
        if user.is_account_locked():
            remaining_time = user.account_locked_until - timezone.now()
            minutes = int(remaining_time.total_seconds() / 60)
            messages.error(self.request, f'Compte temporairement verrouillé. Réessayez dans {minutes} minutes.')
            AuditLog.log_action(
                user=user,
                action='login',
                ip_address=ip_address,
                user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
                success=False,
                error_message='Compte verrouillé'
            )
            return self.form_invalid(form)

        # Authentifier l'utilisateur
        if user.two_factor_enabled:
            # Stocker l'utilisateur dans la session pour la vérification 2FA
            self.request.session['user_id'] = user.id
            self.request.session['ip_address'] = ip_address
            return redirect('verify_2fa')
        
        # Connexion normale
        login(self.request, user)
        user.reset_failed_login()
        user.last_login_ip = ip_address
        user.save()
        
        # Journaliser la connexion
        AuditLog.log_action(
            user=user,
            action='login',
            ip_address=ip_address,
            user_agent=self.request.META.get('HTTP_USER_AGENT', '')
        )
        
        return super().form_valid(form)

    def form_invalid(self, form):
        username = form.cleaned_data.get('username')
        try:
            user = User.objects.get(username=username)
            user.increment_failed_login()
        except User.DoesNotExist:
            pass
        
        return super().form_invalid(form)

@login_required
def setup_2fa(request):
    if request.method == 'POST':
        user = request.user
        if not user.two_factor_secret:
            user.generate_two_factor_secret()
        
        # Générer le QR code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(user.get_two_factor_qr_code())
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convertir l'image en base64
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        qr_code = base64.b64encode(buffer.getvalue()).decode()
        
        return render(request, 'core/setup_2fa.html', {
            'qr_code': qr_code,
            'secret': user.two_factor_secret
        })
    
    return render(request, 'core/setup_2fa.html')

@login_required
def verify_2fa_setup(request):
    if request.method == 'POST':
        code = request.POST.get('code')
        user = request.user
        
        if user.verify_two_factor_code(code):
            user.two_factor_enabled = True
            user.save()
            messages.success(request, 'L\'authentification à deux facteurs a été activée avec succès.')
            AuditLog.log_action(
                user=user,
                action='security',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                details={'action': '2fa_enabled'}
            )
            return redirect('profile')
        else:
            messages.error(request, 'Code invalide. Veuillez réessayer.')
    
    return render(request, 'core/verify_2fa_setup.html')

def verify_2fa(request):
    if 'user_id' not in request.session:
        return redirect('login')
    
    if request.method == 'POST':
        code = request.POST.get('code')
        user = get_object_or_404(User, id=request.session['user_id'])
        
        if user.verify_two_factor_code(code):
            login(request, user)
            user.reset_failed_login()
            user.last_login_ip = request.session.get('ip_address')
            user.save()
            
            # Journaliser la connexion
            AuditLog.log_action(
                user=user,
                action='login',
                ip_address=request.session.get('ip_address'),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
            
            # Nettoyer la session
            del request.session['user_id']
            del request.session['ip_address']
            
            return redirect('accueil')
        else:
            messages.error(request, 'Code invalide. Veuillez réessayer.')
    
    return render(request, 'core/verify_2fa.html')

@login_required
def disable_2fa(request):
    if request.method == 'POST':
        code = request.POST.get('code')
        user = request.user
        
        if user.verify_two_factor_code(code):
            user.two_factor_enabled = False
            user.two_factor_secret = ''
            user.save()
            messages.success(request, 'L\'authentification à deux facteurs a été désactivée.')
            AuditLog.log_action(
                user=user,
                action='security',
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                details={'action': '2fa_disabled'}
            )
            return redirect('profile')
        else:
            messages.error(request, 'Code invalide. Veuillez réessayer.')
    
    return render(request, 'core/disable_2fa.html')

@user_passes_test(lambda u: u.is_staff)
def audit_logs(request):
    logs = AuditLog.objects.all().select_related('user')
    return render(request, 'core/audit_logs.html', {'logs': logs})

@login_required
def liste_produits(request):
    """
    Vue pour le catalogue des produits.
    """
    produits = Produit.objects.filter(actif=True)
    return render(request, 'core/catalogue.html', {'produits': produits})

@login_required
def detail_produit(request, slug):
    produit = get_object_or_404(Produit, slug=slug)
    # Le modèle Produit n'a pas de champ 'categorie' ici.
    # On récupère simplement d'autres produits actifs en guise de "similaires".
    produits_similaires = Produit.objects.filter(actif=True).exclude(id=produit.id)[:4]
    
    context = {
        'produit': produit,
        'produits_similaires': produits_similaires,
        'title': produit.nom
    }
    return render(request, 'core/produit_detail.html', context)

@login_required
def liste_commandes(request):
    commandes = Commande.objects.all().order_by('-date_commande')
    return render(request, 'core/commandes/liste.html', {'commandes': commandes})

@login_required
def detail_commande(request, pk):
    commande = get_object_or_404(Commande, pk=pk)
    return render(request, 'core/commandes/detail.html', {'commande': commande})

@login_required
def liste_stock(request):
    stocks = Stock.objects.all()
    return render(request, 'core/stock/liste.html', {'stocks': stocks})

@login_required
def liste_utilisateurs(request):
    utilisateurs = User.objects.all()
    return render(request, 'core/utilisateurs/liste.html', {'utilisateurs': utilisateurs})

@login_required
def detail_utilisateur(request, pk):
    utilisateur = get_object_or_404(User, pk=pk)
    return render(request, 'core/utilisateurs/detail.html', {'utilisateur': utilisateur})

@login_required
def liste_notifications(request):
    notifications = Notification.objects.filter(
        utilisateur=request.user
    ).order_by('-date_creation')
    return render(request, 'core/notifications/liste.html', {'notifications': notifications})

@login_required
def marquer_notification_lue(request, pk):
    notification = get_object_or_404(Notification, pk=pk, utilisateur=request.user)
    notification.lu = True
    notification.save()
    return redirect('liste_notifications')

@login_required
def liste_audit_logs(request):
    logs = AuditLog.objects.all().order_by('-date')
    return render(request, 'core/audit_logs.html', {'logs': logs})

@login_required
def gestion_ventes(request):
    # Récupération des filtres
    statut = request.GET.get('statut')
    date_debut = request.GET.get('date_debut')
    date_fin = request.GET.get('date_fin')

    # Filtrage des commandes
    commandes = Commande.objects.all()
    if statut:
        commandes = commandes.filter(statut=statut)
    if date_debut:
        commandes = commandes.filter(date_commande__gte=date_debut)
    if date_fin:
        commandes = commandes.filter(date_commande__lte=date_fin)

    # Traitement des actions POST
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_statut':
            commande_id = request.POST.get('commande_id')
            nouveau_statut = request.POST.get('statut')
            commentaire = request.POST.get('commentaire', '')
            
            commande = get_object_or_404(Commande, id=commande_id)
            commande.statut = nouveau_statut
            commande.save()
            
            # Créer une notification pour le client
            Notification.objects.create(
                utilisateur=commande.client,
                type='commande',
                titre=f'Mise à jour de votre commande #{commande.numero}',
                message=f'Le statut de votre commande a été mis à jour : {commande.get_statut_display()}',
                lien=f'/commande/{commande.id}/'
            )
            
            messages.success(request, f'Statut de la commande #{commande.numero} mis à jour avec succès')
            return redirect('gestion_ventes')

    context = {
        'commandes': commandes,
    }
    return render(request, 'core/gestion_ventes.html', context)

@login_required
def gestion_produits(request):
    # Récupération des filtres
    categorie_id = request.GET.get('categorie')
    statut = request.GET.get('statut')
    recherche = request.GET.get('recherche')

    # Filtrage des produits
    produits = Produit.objects.all()
    if categorie_id:
        produits = produits.filter(categorie_id=categorie_id)
    if statut:
        produits = produits.filter(actif=(statut == 'actif'))
    if recherche:
        produits = produits.filter(
            Q(nom__icontains=recherche) | 
            Q(code__icontains=recherche) |
            Q(description__icontains=recherche)
        )

    # Traitement des actions POST
    if request.method == 'POST':
        action = request.POST.get('action')
        produit_id = request.POST.get('produit_id')
        produit = get_object_or_404(Produit, id=produit_id)

        if action == 'toggle_actif':
            produit.actif = not produit.actif
            produit.save()
            messages.success(request, f'Statut du produit {produit.nom} mis à jour avec succès')
        elif action == 'delete':
            produit.delete()
            messages.success(request, f'Produit {produit.nom} supprimé avec succès')

        return redirect('gestion_produits')

    context = {
        'produits': produits,
    }
    return render(request, 'core/gestion_produits.html', context)

@login_required
def gestion_utilisateurs(request):
    # Récupération des filtres
    role = request.GET.get('role')
    statut = request.GET.get('statut')
    recherche = request.GET.get('recherche')

    # Filtrage des utilisateurs
    utilisateurs = User.objects.all()
    if role:
        utilisateurs = utilisateurs.filter(role=role)
    if statut:
        utilisateurs = utilisateurs.filter(is_active=(statut == 'actif'))
    if recherche:
        utilisateurs = utilisateurs.filter(
            Q(username__icontains=recherche) | 
            Q(email__icontains=recherche) |
            Q(first_name__icontains=recherche) |
            Q(last_name__icontains=recherche)
        )

    # Traitement des actions POST
    if request.method == 'POST':
        action = request.POST.get('action')
        utilisateur_id = request.POST.get('utilisateur_id')
        utilisateur = get_object_or_404(User, id=utilisateur_id)

        if action == 'toggle_active':
            utilisateur.is_active = not utilisateur.is_active
            utilisateur.save()
            messages.success(request, f'Statut de l\'utilisateur {utilisateur.username} mis à jour avec succès')
        elif action == 'delete':
            if utilisateur != request.user:  # Empêcher l'auto-suppression
                utilisateur.delete()
                messages.success(request, f'Utilisateur {utilisateur.username} supprimé avec succès')
            else:
                messages.error(request, 'Vous ne pouvez pas supprimer votre propre compte')

        return redirect('gestion_utilisateurs')

    context = {
        'utilisateurs': utilisateurs,
        'roles': User.ROLE_CHOICES,
    }
    return render(request, 'core/gestion_utilisateurs.html', context)

@login_required
def rapports(request):
    """
    Vue pour les rapports.
    """
    # Calcul des statistiques
    total_ventes = Commande.objects.filter(statut='complete').aggregate(total=Sum('montant_total'))['total'] or 0
    total_produits = Produit.objects.count()
    total_clients = Client.objects.count()
    total_commandes = Commande.objects.count()

    # Dernières commandes
    dernieres_commandes = Commande.objects.order_by('-date_commande')[:5]

    # Produits populaires (les plus vendus)
    produits_populaires_ids = CommandeItem.objects.values('produit_id')\
        .annotate(total_vendu=Sum('quantite'))\
        .order_by('-total_vendu').values_list('produit_id', flat=True)[:5]
    
    produits_populaires = Produit.objects.filter(id__in=list(produits_populaires_ids))

    context = {
        'title': 'Rapports | iRetailPro',
        'total_ventes': total_ventes,
        'total_produits': total_produits,
        'total_clients': total_clients,
        'total_commandes': total_commandes,
        'dernieres_commandes': dernieres_commandes,
        'produits_populaires': produits_populaires,
    }
    return render(request, 'core/rapports.html', context)

@login_required
def admin_rapports(request):
    """Rapports admin"""
    return render(request, 'core/admin/rapports.html')

@login_required
def admin_configuration(request):
    """Configuration admin"""
    # On utilise get_or_create pour s'assurer qu'un seul objet de config existe
    config, created = ConfigurationGenerale.objects.get_or_create(id=1)
    
    if request.method == 'POST':
        form = ConfigurationGeneraleForm(request.POST, request.FILES, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, "Les paramètres généraux ont été mis à jour avec succès.")
            return redirect('admin_configuration')
        else:
            messages.error(request, "Veuillez corriger les erreurs ci-dessous.")
    else:
        form = ConfigurationGeneraleForm(instance=config)
        
    context = {
        'form': form,
        'title': 'Configuration | iRetailPro'
    }
    return render(request, 'core/admin/configuration.html', context)

@login_required
def configuration_paiement(request):
    config, created = PaiementConfiguration.objects.get_or_create(id=1)
    
    if request.method == 'POST':
        form = PaiementConfigurationForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, "La configuration des paiements a été mise à jour.")
            return redirect('configuration_paiement')
    else:
        form = PaiementConfigurationForm(instance=config)
        
    context = {
        'form': form,
        'title': 'Configuration des Paiements | iRetailPro'
    }
    return render(request, 'core/admin/configuration_paiement.html', context)

@login_required
def configuration_livraison(request):
    config, created = ConfigurationLivraison.objects.get_or_create(id=1)
    if request.method == 'POST':
        form = ConfigurationLivraisonForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, "La configuration de la livraison a été mise à jour.")
            return redirect('configuration_livraison')
    else:
        form = ConfigurationLivraisonForm(instance=config)
    context = {
        'form': form,
        'title': 'Configuration de la Livraison | iRetailPro'
    }
    return render(request, 'core/admin/configuration_livraison.html', context)

@login_required
def configuration_securite(request):
    config, created = ConfigurationSecurite.objects.get_or_create(id=1)
    if request.method == 'POST':
        form = ConfigurationSecuriteForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, "La configuration de la sécurité a été mise à jour.")
            return redirect('configuration_securite')
    else:
        form = ConfigurationSecuriteForm(instance=config)
    context = {
        'form': form,
        'title': 'Configuration de la Sécurité | iRetailPro'
    }
    return render(request, 'core/admin/configuration_securite.html', context)

# Vues d'authentification
def login_view(request):
    """
    Vue pour le choix du type de connexion.
    """
    # Ne pas rediriger les utilisateurs connectés - afficher toujours la page de choix
    context = {
        'title': 'Connexion | iRetailPro'
    }
    return render(request, 'karl-master/login-choice.html', context)

def client_login_view(request):
    """
    Vue pour la connexion client.
    """
    # Ne pas rediriger automatiquement - afficher toujours la page de connexion client
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        remember_me = request.POST.get('remember_me')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            # Vérifier que c'est bien un client (pas admin)
            if hasattr(user, 'is_staff') and user.is_staff:
                messages.error(request, 'Accès refusé. Utilisez la connexion administrateur.')
                return render(request, 'karl-master/client-login.html', {'title': 'Connexion Client | iRetailPro'})
            
            login(request, user)
            
            # Gérer "Se souvenir de moi"
            if not remember_me:
                request.session.set_expiry(0)
            
            # Rediriger vers la page demandée ou l'accueil
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            else:
                return redirect('core:karl_index')
        else:
            messages.error(request, 'Nom d\'utilisateur ou mot de passe incorrect.')
    
    context = {
        'title': 'Connexion Client | iRetailPro'
    }
    return render(request, 'karl-master/client-login.html', context)

def admin_login_view(request):
    """
    Vue pour la connexion administrateur.
    """
    # Rediriger les administrateurs déjà connectés vers le dashboard
    if request.user.is_authenticated:
        if hasattr(request.user, 'is_staff') and request.user.is_staff:
            return redirect('core:dashboard')
        else:
            return redirect('core:karl_index')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        remember_me = request.POST.get('remember_me')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            # Vérifier que c'est bien un administrateur
            if not (hasattr(user, 'is_staff') and user.is_staff):
                messages.error(request, 'Accès refusé. Vous n\'avez pas les privilèges administrateur.')
                return render(request, 'karl-master/admin-login.html', {'title': 'Connexion Administrateur | iRetailPro'})
            
            login(request, user)
            
            # Gérer "Se souvenir de moi"
            if not remember_me:
                request.session.set_expiry(0)
            
            # Rediriger vers le dashboard pour les admins
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            else:
                return redirect('core:dashboard')
        else:
            messages.error(request, 'Identifiant ou mot de passe incorrect.')
    
    context = {
        'title': 'Connexion Administrateur | iRetailPro'
    }
    return render(request, 'karl-master/admin-login.html', context)

def logout_view(request):
    """Vue de déconnexion"""
    from django.contrib.auth import logout
    logout(request)
    messages.success(request, 'Vous avez été déconnecté avec succès.')
    return redirect('core:login')

@login_required
def widgets(request):
    """
    Vue pour les widgets.
    """
    context = {
        'title': 'Widgets | iRetailPro'
    }
    return render(request, 'core/widgets.html', context)

@login_required
def charts_morris(request):
    """
    Vue pour les graphiques Morris.
    """
    context = {
        'title': 'Graphiques Morris | iRetailPro'
    }
    return render(request, 'core/charts_morris.html', context)

@login_required
def charts_flot(request):
    """
    Vue pour les graphiques Flot.
    """
    context = {
        'title': 'Graphiques Flot | iRetailPro'
    }
    return render(request, 'core/charts_flot.html', context)

@login_required
def charts_inline(request):
    """
    Vue pour les graphiques inline.
    """
    context = {
        'title': 'Graphiques Inline | iRetailPro'
    }
    return render(request, 'core/charts_inline.html', context)

@login_required
def ui_general(request):
    """
    Vue pour l'interface utilisateur générale.
    """
    context = {
        'title': 'UI Générale | iRetailPro'
    }
    return render(request, 'core/ui_general.html', context)

@login_required
def ui_icons(request):
    """
    Vue pour les icônes.
    """
    context = {
        'title': 'Icônes | iRetailPro'
    }
    return render(request, 'core/ui_icons.html', context)

@login_required
def ui_buttons(request):
    """
    Vue pour les boutons.
    """
    context = {
        'title': 'Boutons | iRetailPro'
    }
    return render(request, 'core/ui_buttons.html', context)

@login_required
def ui_sliders(request):
    """
    Vue pour les sliders.
    """
    context = {
        'title': 'Sliders | iRetailPro'
    }
    return render(request, 'core/ui_sliders.html', context)

@login_required
def ui_timeline(request):
    """
    Vue pour la timeline.
    """
    context = {
        'title': 'Timeline | iRetailPro'
    }
    return render(request, 'core/ui_timeline.html', context)

@login_required
def forms_general(request):
    """
    Vue pour les formulaires généraux.
    """
    context = {
        'title': 'Formulaires Généraux | iRetailPro'
    }
    return render(request, 'core/forms_general.html', context)

@login_required
def forms_advanced(request):
    """
    Vue pour les formulaires avancés.
    """
    context = {
        'title': 'Formulaires Avancés | iRetailPro'
    }
    return render(request, 'core/forms_advanced.html', context)

@login_required
def forms_editors(request):
    """
    Vue pour les éditeurs de formulaires.
    """
    context = {
        'title': 'Éditeurs de Formulaires | iRetailPro'
    }
    return render(request, 'core/forms_editors.html', context)

@login_required
def tables_simple(request):
    """
    Vue pour les tableaux simples.
    """
    context = {
        'title': 'Tableaux Simples | iRetailPro'
    }
    return render(request, 'core/tables_simple.html', context)

@login_required
def tables_data(request):
    """
    Vue pour les tableaux de données.
    """
    context = {
        'title': 'Tableaux de Données | iRetailPro'
    }
    return render(request, 'core/tables_data.html', context)

@login_required
def calendar(request):
    """
    Vue pour le calendrier.
    """
    context = {
        'title': 'Calendrier | iRetailPro'
    }
    return render(request, 'core/calendar.html', context)

@login_required
def mailbox(request):
    """
    Vue pour la boîte aux lettres.
    """
    context = {
        'title': 'Boîte aux Lettres | iRetailPro'
    }
    return render(request, 'core/mailbox.html', context)

@login_required
def examples_invoice(request):
    """
    Vue pour l'exemple de facture.
    """
    context = {
        'title': 'Exemple Facture | iRetailPro',
        'today': timezone.now()
    }
    return render(request, 'core/examples_invoice.html', context)

@login_required
def examples_login(request):
    """
    Vue pour l'exemple de connexion.
    """
    context = {
        'title': 'Exemple Connexion | iRetailPro'
    }
    return render(request, 'core/examples_login.html', context)

@login_required
def examples_register(request):
    """
    Vue pour l'exemple d'inscription.
    """
    context = {
        'title': 'Exemple Inscription | iRetailPro'
    }
    return render(request, 'core/examples_register.html', context)

@login_required
def examples_lockscreen(request):
    """
    Vue pour l'exemple d'écran de verrouillage.
    """
    context = {
        'title': 'Exemple Écran de Verrouillage | iRetailPro'
    }
    return render(request, 'core/examples_lockscreen.html', context)

@login_required
def examples_404(request):
    """
    Vue pour l'exemple d'erreur 404.
    """
    context = {
        'title': 'Erreur 404 | iRetailPro'
    }
    return render(request, 'core/examples_404.html', context)

@login_required
def examples_500(request):
    """
    Vue pour l'exemple d'erreur 500.
    """
    context = {
        'title': 'Erreur 500 | iRetailPro'
    }
    return render(request, 'core/examples_500.html', context)

@login_required
def examples_blank(request):
    """
    Vue pour l'exemple de page blanche.
    """
    context = {
        'title': 'Page Blanche | iRetailPro'
    }
    return render(request, 'core/examples_blank.html', context)

@login_required
def ecommerce_orders(request):
    """
    Vue pour les commandes e-commerce.
    """
    context = {
        'title': 'Commandes E-commerce | iRetailPro'
    }
    return render(request, 'core/ecommerce_orders.html', context)

@login_required
def order_detail(request, pk):
    """
    Vue pour les détails d'une commande e-commerce.
    """
    context = {
        'title': f'Détails Commande #{pk} | iRetailPro'
    }
    return render(request, 'core/order_detail.html', context)

@login_required
def order_cancel(request, pk):
    """
    Vue pour annuler une commande e-commerce.
    """
    context = {
        'title': f'Annuler Commande #{pk} | iRetailPro'
    }
    return render(request, 'core/order_cancel.html', context)

@login_required
def ecommerce_customers(request):
    """
    Vue pour les clients e-commerce.
    """
    context = {
        'title': 'Clients E-commerce | iRetailPro'
    }
    return render(request, 'core/ecommerce_customers.html', context)

@login_required
def generate_receipt(request, format, pk):
    """
    Vue pour générer un reçu.
    """
    commande = get_object_or_404(Commande, id=pk)
    context = {
        'commande': commande,
        'format': format
    }
    return render(request, 'core/generate_receipt.html', context)

# Vues manquantes
@login_required
def sales_pos(request):
    """
    Vue pour le point de vente.
    """
    context = {
        'title': 'Point de Vente | iRetailPro'
    }
    return render(request, 'core/sales_pos.html', context)

@login_required
def sale_new(request):
    """
    Vue pour créer une nouvelle vente.
    """
    context = {
        'title': 'Nouvelle Vente | iRetailPro'
    }
    return render(request, 'core/sale_new.html', context)

@login_required
def sale_detail(request, pk):
    """
    Vue pour les détails d'une vente.
    """
    context = {
        'title': f'Détails Vente #{pk} | iRetailPro'
    }
    return render(request, 'core/sale_detail.html', context)

@login_required
def sales_history(request):
    """
    Vue pour l'historique des ventes.
    """
    context = {
        'title': 'Historique des Ventes | iRetailPro'
    }
    return render(request, 'core/sales_history.html', context)

# Vues manquantes pour les clients
@login_required
def clients_list(request):
    """
    Vue pour la liste des clients.
    """
    # Récupérer tous les clients
    clients_qs = Client.objects.all().order_by('-date_creation')

    # Adapter les champs attendus par le template
    clients_adaptes = []
    for c in clients_qs:
        # Découper le nom en prénom/nom si possible
        parts = (c.nom or '').strip().split(' ', 1)
        first_name = parts[0] if parts else ''
        last_name = parts[1] if len(parts) > 1 else ''

        commandes_count = c.get_nombre_commandes()
        derniere_commande = c.get_derniere_commande()
        is_active = (c.statut == 'actif')

        # Objet léger compatible avec le template
        obj = type('ClientView', (), {})()
        obj.id = c.id
        obj.pk = c.pk
        obj.first_name = first_name
        obj.last_name = last_name
        obj.email = c.email
        obj.telephone = getattr(c, 'telephone', '')
        obj.is_active = is_active
        obj.commandes_count = commandes_count
        obj.derniere_commande = derniere_commande
        clients_adaptes.append(obj)

    # Statistiques simples
    total_clients = clients_qs.count()
    clients_actifs = clients_qs.filter(statut='actif').count()
    from django.db.models import Sum
    total_commandes = Commande.objects.count()
    ca_total = Commande.objects.aggregate(total=Sum('montant_total'))['total'] or 0

    # Clients récents (5 derniers)
    clients_recents = clients_qs[:5]

    context = {
        'title': 'Liste des Clients | iRetailPro',
        'clients': clients_adaptes,
        'clients_recents': clients_recents,
        'total_clients': total_clients,
        'clients_actifs': clients_actifs,
        'total_commandes': total_commandes,
        'ca_total': ca_total,
    }
    return render(request, 'core/clients_list.html', context)

@login_required
def client_add(request):
    """
    Vue pour ajouter un client.
    """
    context = {
        'title': 'Ajouter un Client | iRetailPro'
    }
    return render(request, 'core/client_add.html', context)

@login_required
def client_detail(request, pk):
    """
    Vue pour les détails d'un client.
    """
    context = {
        'title': f'Détails Client #{pk} | iRetailPro'
    }
    return render(request, 'core/client_detail.html', context)

@login_required
def client_edit(request, pk):
    """
    Vue pour modifier un client.
    """
    context = {
        'title': f'Modifier Client #{pk} | iRetailPro'
    }
    return render(request, 'core/client_edit.html', context)

@login_required
def client_delete(request, pk):
    """
    Vue pour supprimer un client.
    """
    context = {
        'title': f'Supprimer Client #{pk} | iRetailPro'
    }
    return render(request, 'core/client_delete.html', context)

@login_required
def client_toggle_status(request, pk):
    """
    Vue pour changer le statut d'un client.
    """
    context = {
        'title': f'Changer Statut Client #{pk} | iRetailPro'
    }
    return render(request, 'core/client_toggle_status.html', context)

@login_required
def client_commandes(request, pk):
    """
    Vue pour les commandes d'un client.
    """
    context = {
        'title': f'Commandes Client #{pk} | iRetailPro'
    }
    return render(request, 'core/client_commandes.html', context)

# Vues manquantes pour les utilisateurs
@login_required
def users_list(request):
    """
    Vue pour la liste des utilisateurs.
    """
    context = {
        'title': 'Liste des Utilisateurs | iRetailPro'
    }
    return render(request, 'core/users_list.html', context)

@login_required
def user_add(request):
    """
    Vue pour ajouter un utilisateur.
    """
    context = {
        'title': 'Ajouter un Utilisateur | iRetailPro'
    }
    return render(request, 'core/user_add.html', context)

@login_required
def user_detail(request, pk):
    """
    Vue pour les détails d'un utilisateur.
    """
    context = {
        'title': f'Détails Utilisateur #{pk} | iRetailPro'
    }
    return render(request, 'core/user_detail.html', context)

@login_required
def user_edit(request, pk):
    """
    Vue pour modifier un utilisateur.
    """
    context = {
        'title': f'Modifier Utilisateur #{pk} | iRetailPro'
    }
    return render(request, 'core/user_edit.html', context)

# Vues manquantes pour les notifications
@login_required
def notification_mark_read(request):
    """
    Vue pour marquer les notifications comme lues.
    """
    if request.method == 'POST':
        notification_id = request.POST.get('notification_id')
        if notification_id:
            # Marquer une notification spécifique comme lue
            Notification.objects.filter(id=notification_id, utilisateur=request.user).update(lu=True)
            messages.success(request, 'Notification marquée comme lue.')
        else:
            # Marquer toutes les notifications comme lues
            Notification.objects.filter(utilisateur=request.user, lu=False).update(lu=True)
            messages.success(request, 'Toutes les notifications ont été marquées comme lues.')
    
    return redirect('core:notifications')

# Vues manquantes pour les retours
@login_required
def returns(request):
    """
    Vue pour les retours.
    """
    context = {
        'title': 'Retours | iRetailPro'
    }
    return render(request, 'core/returns.html', context)

@login_required
def return_new(request):
    """
    Vue pour créer un nouveau retour.
    """
    context = {
        'title': 'Nouveau Retour | iRetailPro'
    }
    return render(request, 'core/return_new.html', context)

@login_required
def return_detail(request, pk):
    """
    Vue pour les détails d'un retour.
    """
    context = {
        'title': f'Détails Retour #{pk} | iRetailPro'
    }
    return render(request, 'core/return_detail.html', context)

# Vues manquantes pour les commandes
@login_required
def commandes_list(request):
    """
    Vue pour la liste des commandes.
    """
    commandes = Commande.objects.select_related('client').all().order_by('-date_commande')
    context = {
        'commandes': commandes,
        'title': 'Liste des Commandes | iRetailPro'
    }
    return render(request, 'core/commandes_list.html', context)

@login_required
def commande_add(request):
    """
    Vue pour ajouter une commande.
    """
    if request.method == 'POST':
        # Logique de traitement du formulaire ici
        # ...
        pass

    clients = Client.objects.filter(statut='actif').order_by('nom')
    produits = Produit.objects.filter(actif=True).order_by('nom')
    
    context = {
        'title': 'Nouvelle Commande | iRetailPro',
        'clients': clients,
        'produits': produits,
        'statut_choices': Commande.STATUT_CHOICES,
        'paiement_choices': Commande.METHODE_PAIEMENT_CHOICES,
        'today': timezone.now()
    }
    return render(request, 'core/commande_add.html', context)

@login_required
def commande_detail(request, pk):
    """
    Vue pour les détails d'une commande.
    """
    context = {
        'title': f'Détails Commande #{pk} | iRetailPro'
    }
    return render(request, 'core/commande_detail.html', context)

@login_required
def commande_edit(request, pk):
    """
    Vue pour modifier une commande.
    """
    context = {
        'title': f'Modifier Commande #{pk} | iRetailPro'
    }
    return render(request, 'core/commande_edit.html', context)

@login_required
def commande_delete(request, pk):
    """
    Vue pour supprimer une commande.
    """
    context = {
        'title': f'Supprimer Commande #{pk} | iRetailPro'
    }
    return render(request, 'core/commande_delete.html', context)

@login_required
def commande_update_status(request, pk):
    """Mettre à jour le statut d'une commande"""
    commande = get_object_or_404(Commande, pk=pk)
    nouveau_statut = request.POST.get('statut')
    
    if nouveau_statut in dict(Commande.STATUT_CHOICES):
        commande.statut = nouveau_statut
        commande.save()
        messages.success(request, f'Statut de la commande mis à jour vers {nouveau_statut}')
    else:
        messages.error(request, 'Statut invalide')
    
    return redirect('commande_detail', pk=pk)

def is_admin_or_vendeur(user):
    return user.is_authenticated and (user.role == 'admin' or user.role == 'vendeur')

# Vues manquantes pour les API
@login_required
def api_produit(request, pk):
    """
    Vue API pour un produit.
    """
    context = {
        'title': f'API Produit #{pk} | iRetailPro'
    }
    return render(request, 'core/api_produit.html', context)

@login_required
def stock_alertes(request):
    produits_rupture = Produit.objects.filter(stock_actuel=0)
    produits_faible_stock = Produit.objects.select_related('stock_info').filter(
        stock_actuel__gt=0, 
        stock_actuel__lte=F('stock_info__seuil_alerte')
    )
    produits_ok = Produit.objects.select_related('stock_info').filter(
        stock_actuel__gt=F('stock_info__seuil_alerte')
    ).count()
    
    alertes_critiques = produits_rupture.count()
    alertes_warning = produits_faible_stock.count()
    
    commandes_en_cours = Commande.objects.filter(statut='en_cours').count()
    
    context = {
        'produits_rupture': produits_rupture,
        'produits_faible_stock': produits_faible_stock,
        'alertes_critiques': alertes_critiques,
        'alertes_warning': alertes_warning,
        'commandes_en_cours': commandes_en_cours,
        'produits_ok': produits_ok,
    }
    return render(request, 'core/stock_alertes.html', context)

@login_required
def gerer_variantes(request):
    """Vue principale pour gérer les variantes de produits"""
    variantes = VarianteProduit.objects.select_related('produit').all().order_by('produit__nom', 'nom', 'valeur')
    
    context = {
        'variantes': variantes,
        'title': 'Gestion des Variantes | iRetailPro'
    }
    return render(request, 'core/variantes/liste.html', context)

@login_required
def variante_add(request):
    """Vue pour ajouter une nouvelle variante"""
    if request.method == 'POST':
        form = VarianteProduitForm(request.POST)
        if form.is_valid():
            variante = form.save()
            messages.success(request, f'Variante "{variante.valeur}" ajoutée avec succès.')
            return redirect('core:variantes_liste')
    else:
        form = VarianteProduitForm()
    
    context = {
        'form': form,
        'title': 'Nouvelle Variante | iRetailPro',
        'submit_text': 'Créer la variante'
    }
    return render(request, 'core/variantes/form.html', context)

@login_required
def variante_edit(request, pk):
    """Vue pour modifier une variante existante"""
    variante = get_object_or_404(VarianteProduit, pk=pk)
    
    if request.method == 'POST':
        form = VarianteProduitForm(request.POST, instance=variante)
        if form.is_valid():
            form.save()
            messages.success(request, f'Variante "{variante.valeur}" modifiée avec succès.')
            return redirect('core:variantes_liste')
    else:
        form = VarianteProduitForm(instance=variante)
    
    context = {
        'form': form,
        'variante': variante,
        'title': f'Modifier Variante | iRetailPro',
        'submit_text': 'Modifier la variante'
    }
    return render(request, 'core/variantes/form.html', context)

@login_required
def variante_delete(request, pk):
    """Vue pour supprimer une variante"""
    variante = get_object_or_404(VarianteProduit, pk=pk)
    
    if request.method == 'POST':
        nom_variante = variante.valeur
        variante.delete()
        messages.success(request, f'Variante "{nom_variante}" supprimée avec succès.')
        return redirect('core:variantes_liste')
    
    context = {
        'variante': variante,
        'title': f'Supprimer Variante | iRetailPro'
    }
    return render(request, 'core/variantes/delete.html', context)

@login_required
def variante_detail(request, pk):
    """Vue pour afficher les détails d'une variante"""
    variante = get_object_or_404(VarianteProduit, pk=pk)
    
    context = {
        'variante': variante,
        'title': f'Détails Variante | iRetailPro'
    }
    return render(request, 'core/variantes/detail.html', context)

@login_required
def variantes_produit(request, produit_id):
    """Vue pour afficher toutes les variantes d'un produit spécifique"""
    produit = get_object_or_404(Produit, pk=produit_id)
    variantes = produit.variantes.all().order_by('nom', 'valeur')
    
    context = {
        'produit': produit,
        'variantes': variantes,
        'title': f'Variantes de {produit.nom} | iRetailPro'
    }
    return render(request, 'core/variantes/produit_variantes.html', context)

@login_required
def organiser_categories(request):
    return redirect('core:categories_list')

@login_required
def categories_list(request):
    categories = Categorie.objects.all().order_by('nom')
    return render(request, 'core/categories_list.html', {'categories': categories})

@login_required
def categorie_add(request):
    if request.method == 'POST':
        form = CategorieForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                categorie = form.save()
                messages.success(request, 'La catégorie a été créée avec succès.')
                return redirect('core:categories_list')
            except IntegrityError:
                form.add_error(None, "Une catégorie avec le même slug existe déjà. Veuillez changer le nom.")
    else:
        form = CategorieForm()
    
    return render(request, 'core/categorie_form.html', {
        'form': form,
        'title': 'Nouvelle catégorie',
        'submit_text': 'Créer la catégorie'
    })

@login_required
def categorie_edit(request, pk):
    categorie = get_object_or_404(Categorie, pk=pk)
    if request.method == 'POST':
        form = CategorieForm(request.POST, request.FILES, instance=categorie)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, 'Catégorie modifiée avec succès.')
                return redirect('core:categories_list')
            except IntegrityError:
                form.add_error(None, "Une catégorie avec le même slug existe déjà. Veuillez changer le nom.")
    else:
        form = CategorieForm(instance=categorie)
    return render(request, 'core/categorie_form.html', {
        'form': form,
        'title': 'Modifier la catégorie',
        'submit_text': 'Enregistrer'
    })

@login_required
def categorie_delete(request, pk):
    categorie = get_object_or_404(Categorie, pk=pk)
    if request.method == 'POST':
        nom = categorie.nom
        categorie.delete()
        messages.success(request, f'Catégorie "{nom}" supprimée avec succès.')
        return redirect('core:categories_list')
    return render(request, 'core/categorie_confirm_delete.html', {
        'categorie': categorie,
        'title': 'Supprimer la catégorie'
    })

@login_required
def products_management(request):
    """
    Vue pour la gestion complète des produits (CRUD).
    """
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'create':
            # Créer un nouveau produit
            from decimal import Decimal, InvalidOperation
            nom = (request.POST.get('nom') or '').strip()
            code = (request.POST.get('code') or '').strip()
            description = (request.POST.get('description') or '').strip()
            prix_ht_raw = request.POST.get('prix_ht', '0')
            tva_raw = request.POST.get('tva', '20')
            categorie_id = request.POST.get('categorie')
            stock_raw = request.POST.get('stock_actuel', '0')
            image_file = request.FILES.get('image')
            
            try:
                # Validations de base
                if not nom:
                    messages.error(request, 'Le nom du produit est requis.')
                    raise ValueError('nom manquant')
                if not code:
                    messages.error(request, 'Le code produit est requis.')
                    raise ValueError('code manquant')

                try:
                    prix_ht = Decimal(str(prix_ht_raw or '0'))
                    tva = Decimal(str(tva_raw or '20'))
                except (InvalidOperation, ValueError):
                    messages.error(request, 'Prix HT ou TVA invalide.')
                    raise
                try:
                    stock_actuel = int(stock_raw or '0')
                except ValueError:
                    messages.error(request, 'Stock actuel invalide.')
                    raise

                categorie = Categorie.objects.get(id=categorie_id) if categorie_id else None
                produit = Produit.objects.create(
                    code=code,
                    nom=nom,
                    description=description,
                    prix_ht=prix_ht,
                    tva=tva,
                    categorie=categorie,
                    stock_actuel=stock_actuel,
                    actif=True,
                    image=image_file if image_file else None
                )
                messages.success(request, f'Produit "{nom}" créé avec succès !')
                return redirect('core:products_management')
            except IntegrityError:
                messages.error(request, 'Le code ou le slug existe déjà. Veuillez utiliser un autre code/nom.')
            except Exception as e:
                messages.error(request, f'Erreur lors de la création : {str(e)}')
        
        elif action == 'update':
            # Modifier un produit existant
            from decimal import Decimal, InvalidOperation
            produit_id = request.POST.get('produit_id')
            nom = (request.POST.get('nom') or '').strip()
            code = (request.POST.get('code') or '').strip()
            description = (request.POST.get('description') or '').strip()
            prix_ht_raw = request.POST.get('prix_ht', '0')
            tva_raw = request.POST.get('tva', '20')
            categorie_id = request.POST.get('categorie')
            stock_raw = request.POST.get('stock_actuel', '0')
            actif = request.POST.get('actif') == 'on'
            image_file = request.FILES.get('image')
            
            try:
                produit = Produit.objects.get(id=produit_id)
                if not nom:
                    messages.error(request, 'Le nom du produit est requis.')
                    raise ValueError('nom manquant')
                if not code:
                    messages.error(request, 'Le code produit est requis.')
                    raise ValueError('code manquant')
                try:
                    prix_ht = Decimal(str(prix_ht_raw or produit.prix_ht))
                    tva = Decimal(str(tva_raw or produit.tva))
                except (InvalidOperation, ValueError):
                    messages.error(request, 'Prix HT ou TVA invalide.')
                    raise
                try:
                    stock_actuel = int(stock_raw or produit.stock_actuel)
                except ValueError:
                    messages.error(request, 'Stock actuel invalide.')
                    raise

                produit.code = code
                produit.nom = nom
                produit.description = description
                produit.prix_ht = prix_ht
                produit.tva = tva
                produit.stock_actuel = stock_actuel
                produit.actif = actif
                
                if categorie_id:
                    produit.categorie = Categorie.objects.get(id=categorie_id)
                else:
                    produit.categorie = None
                
                try:
                    produit.save()
                except IntegrityError:
                    messages.error(request, 'Le code ou le slug existe déjà. Veuillez utiliser un autre code/nom.')
                    raise
                # Mettre à jour l'image si fournie
                if image_file:
                    produit.image = image_file
                    produit.save(update_fields=['image'])
                messages.success(request, f'Produit "{nom}" modifié avec succès !')
                return redirect('core:products_management')
            except Produit.DoesNotExist:
                messages.error(request, 'Produit non trouvé.')
            except Exception as e:
                messages.error(request, f'Erreur lors de la modification : {str(e)}')
        
        elif action == 'delete':
            # Supprimer un produit
            produit_id = request.POST.get('produit_id')
            try:
                produit = Produit.objects.get(id=produit_id)
                nom_produit = produit.nom
                produit.delete()
                messages.success(request, f'Produit "{nom_produit}" supprimé avec succès !')
                return redirect('core:products_management')
            except Produit.DoesNotExist:
                messages.error(request, 'Produit non trouvé.')
            except Exception as e:
                messages.error(request, f'Erreur lors de la suppression : {str(e)}')
    
    # Récupération des données pour l'affichage avec recherche/tri/pagination
    produits_qs = Produit.objects.all()
    categories = Categorie.objects.all().order_by('nom')

    # Recherche
    q = request.GET.get('q', '').strip()
    if q:
        produits_qs = produits_qs.filter(nom__icontains=q)

    # Filtre catégorie (optionnel)
    category = (request.GET.get('category') or '').strip()
    if category:
        produits_qs = produits_qs.filter(categorie_id=category)

    # Tri
    sort = request.GET.get('sort', 'nom')
    direction = request.GET.get('dir', 'asc')
    allowed_sorts = {'nom', 'date_creation', 'stock_actuel', 'actif'}
    if sort not in allowed_sorts:
        sort = 'nom'
    order_by = sort if direction == 'asc' else f'-{sort}'
    produits_qs = produits_qs.order_by(order_by)

    # Pagination
    page_number = request.GET.get('page', 1)
    paginator = Paginator(produits_qs, 10)
    produits = paginator.get_page(page_number)
    
    # Calculer les statistiques
    produits_actifs = produits_qs.filter(actif=True).count()
    produits_inactifs = produits_qs.filter(actif=False).count()
    produits_rupture = produits_qs.filter(stock_actuel=0).count()
    total_produits = produits_qs.count()
    
    context = {
        'title': 'Gestion des Produits | iRetailPro',
        'produits': produits,
        'categories': categories,
        'category': category,
        'produits_actifs': produits_actifs,
        'produits_inactifs': produits_inactifs,
        'produits_rupture': produits_rupture,
        'total_produits': total_produits,
        'q': q,
        'sort': sort,
        'dir': direction,
    }
    return render(request, 'core/products_management.html', context)

def notifications_sms(request):
    """Vue pour la gestion des notifications SMS."""
    return render(request, 'core/notifications_sms.html')

@login_required
def notifications_email(request):
    """Vue pour la gestion des notifications Email."""
    return render(request, 'core/notifications_email.html')

@login_required
def qr_generate(request):
    qr_image_base64 = None
    compagnie = None
    numero = None
    montant = None
    if request.method == 'POST':
        compagnie = request.POST.get('compagnie')
        numero = request.POST.get('numero')
        montant = request.POST.get('montant')
        # Exemple de payload à encoder dans le QR (à adapter selon les standards des compagnies)
        payload = f"MOBILEMONEY|{compagnie}|{numero}|{montant}"
        qr = qrcode.QRCode(box_size=10, border=4)
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        qr_image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
    return render(request, 'core/qr_generate.html', {
        'qr_image_base64': qr_image_base64,
        'compagnie': compagnie,
        'numero': numero,
        'montant': montant,
    })

@login_required
def qr_scan(request):
    return render(request, 'core/qr_scan.html')
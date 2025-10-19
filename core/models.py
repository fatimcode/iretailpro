from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
import stripe
import uuid
import pyotp
from django.core.validators import MinValueValidator, MaxValueValidator
import qrcode
from io import BytesIO
from django.core.files import File
import random
import string
from datetime import datetime
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import redirect
from decimal import Decimal
from django.utils.text import slugify

stripe.api_key = settings.STRIPE_SECRET_KEY

class User(AbstractUser):
    ROLE_CHOICES = (
        ('admin', 'Administrateur'),
        ('vendeur', 'Vendeur'),
        ('client', 'Client'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')
    telephone = models.CharField(max_length=20, blank=True)
    adresse = models.TextField(blank=True)
    date_inscription = models.DateTimeField(auto_now_add=True)
    deux_facteurs_actif = models.BooleanField(default=False)
    secret_2fa = models.CharField(max_length=32, blank=True)
    derniere_connexion_ip = models.GenericIPAddressField(null=True, blank=True)
    tentatives_echec = models.IntegerField(default=0)
    derniere_tentative = models.DateTimeField(null=True, blank=True)
    compte_bloque_jusquau = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    def generer_secret_2fa(self):
        if not self.secret_2fa:
            self.secret_2fa = pyotp.random_base32()
            self.save()
        return self.secret_2fa

    def verifier_code_2fa(self, code):
        totp = pyotp.TOTP(self.secret_2fa)
        return totp.verify(code)

    def incrementer_tentatives_echec(self):
        self.tentatives_echec += 1
        self.derniere_tentative = timezone.now()
        if self.tentatives_echec >= 5:
            self.compte_bloque_jusquau = timezone.now() + timezone.timedelta(minutes=30)
        self.save()

    def reinitialiser_tentatives_echec(self):
        self.tentatives_echec = 0
        self.derniere_tentative = None
        self.compte_bloque_jusquau = None
        self.save()

    def est_bloque(self):
        if self.compte_bloque_jusquau and timezone.now() < self.compte_bloque_jusquau:
            return True
        return False

    def get_two_factor_qr_code(self):
        secret = self.generer_secret_2fa()
        totp = pyotp.TOTP(secret)
        return totp.provisioning_uri(self.email, issuer_name="iRetailPro")

    def is_account_locked(self):
        """Vérifie si le compte est verrouillé"""
        if self.compte_bloque_jusquau and timezone.now() < self.compte_bloque_jusquau:
            return True
        return False

    class Meta:
        verbose_name = _('Utilisateur')
        verbose_name_plural = _('Utilisateurs')

class AdresseLivraison(models.Model):
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='adresses_livraison')
    nom = models.CharField(max_length=100)
    adresse = models.TextField()
    code_postal = models.CharField(max_length=10)
    ville = models.CharField(max_length=100)
    pays = models.CharField(max_length=100, default='France')
    telephone = models.CharField(max_length=20, blank=True)
    instructions = models.TextField(blank=True)
    par_defaut = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Adresse de livraison')
        verbose_name_plural = _('Adresses de livraison')
        ordering = ['-par_defaut', '-date_creation']

    def __str__(self):
        return f"{self.nom} - {self.utilisateur.username}"

    def save(self, *args, **kwargs):
        if self.par_defaut:
            # Désactiver l'adresse par défaut précédente
            AdresseLivraison.objects.filter(
                utilisateur=self.utilisateur,
                par_defaut=True
            ).exclude(id=self.id).update(par_defaut=False)
        super().save(*args, **kwargs)

def is_admin(user):
    return user.is_authenticated and user.role == 'admin'

@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    # Vue réservée à l'admin
    ...

class AuditLog(models.Model):
    ACTION_CHOICES = (
        ('connexion', 'Connexion'),
        ('deconnexion', 'Déconnexion'),
        ('creation', 'Création'),
        ('modification', 'Modification'),
        ('suppression', 'Suppression'),
        ('paiement', 'Paiement'),
    )

    utilisateur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    details = models.JSONField(null=True, blank=True)
    date = models.DateTimeField(auto_now_add=True)
    succes = models.BooleanField(default=True)
    message_erreur = models.TextField(blank=True)

    class Meta:
        verbose_name = _('Journal d\'audit')
        verbose_name_plural = _('Journaux d\'audit')
        ordering = ['-date']

    def __str__(self):
        return f"{self.action} par {self.utilisateur} le {self.date}"

    @classmethod
    def log_action(cls, utilisateur, action, ip_address=None, user_agent=None, details=None, succes=True, message_erreur=''):
        return cls.objects.create(
            utilisateur=utilisateur,
            action=action,
            ip_address=ip_address,
            user_agent=user_agent,
            details=details,
            succes=succes,
            message_erreur=message_erreur
        )

class Categorie(models.Model):
    nom = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='sous_categories')
    image = models.ImageField(upload_to='categories/', null=True, blank=True)
    slug = models.SlugField(unique=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Catégorie')
        verbose_name_plural = _('Catégories')
        ordering = ['nom']

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.nom)
            candidate = base_slug or "categorie"
            index = 1
            from django.db.models import Q
            while Categorie.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{index}" if base_slug else f"categorie-{index}"
                index += 1
            self.slug = candidate
        else:
            # Garantir l'unicité si le slug fourni est déjà pris par un autre
            base_slug = self.slug
            candidate = base_slug
            index = 1
            while Categorie.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{index}"
                index += 1
            self.slug = candidate
        super().save(*args, **kwargs)

class Produit(models.Model):
    UNITE_CHOICES = (
        ('unite', 'Unité'),
        ('kg', 'Kilogramme'),
        ('g', 'Gramme'),
        ('l', 'Litre'),
        ('ml', 'Millilitre'),
    )

    code = models.CharField(max_length=50, unique=True)
    nom = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    prix_ht = models.DecimalField(max_digits=10, decimal_places=2)
    tva = models.DecimalField(max_digits=4, decimal_places=2, default=20.00)
    unite = models.CharField(max_length=10, choices=UNITE_CHOICES, default='unite')
    stock_actuel = models.IntegerField(default=0)
    image = models.ImageField(upload_to='produits/', null=True, blank=True)
    qr_code = models.ImageField(upload_to='qr_codes/', null=True, blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    categorie = models.ForeignKey('Categorie', related_name='produits', on_delete=models.CASCADE, null=True, blank=True)

    class Meta:
        verbose_name = _('Produit')
        verbose_name_plural = _('Produits')
        ordering = ['nom']

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.nom)
            candidate = base_slug or "produit"
            index = 1
            while Produit.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{index}" if base_slug else f"produit-{index}"
                index += 1
            self.slug = candidate
        else:
            base_slug = self.slug
            candidate = base_slug
            index = 1
            while Produit.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{index}"
                index += 1
            self.slug = candidate
        super().save(*args, **kwargs)
    
    def prix_ttc(self):
        """Calcule le prix TTC"""
        return self.prix_ht * (1 + self.tva / 100)

    def generer_qr_code(self):
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(f"Produit: {self.nom}\nCode: {self.code}\nPrix: {self.prix_ttc()}€")
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)

            self.qr_code.save(f'qr_{self.code}.png', File(buffer), save=False)
            self.save()
        except Exception as e:
            print(f"Erreur génération QR code: {e}")
            # Ne pas bloquer la création du produit si le QR code échoue


    def stock_insuffisant(self):
        return self.stock_actuel <= 5

class VarianteProduit(models.Model):
    TYPE_CHOICES = (
        ('taille', 'Taille'),
        ('couleur', 'Couleur'),
        ('matiere', 'Matière'),
        ('autre', 'Autre')
    )

    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name='variantes')
    nom = models.CharField(max_length=100, choices=TYPE_CHOICES)  # Ancien champ, correspond au type_variante
    valeur = models.CharField(max_length=100)
    prix_supplement = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    stock = models.IntegerField(default=0)
    stock_minimum = models.IntegerField(default=5)
    code_sku = models.CharField(max_length=50, unique=True)  # Ancien champ, correspond à reference
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(default=timezone.now)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Variante de produit')
        verbose_name_plural = _('Variantes de produits')
        ordering = ['produit', 'nom', 'valeur']
        unique_together = ['produit', 'nom', 'valeur']

    def __str__(self):
        return f"{self.produit.nom} - {self.get_nom_display()}: {self.valeur}"

    def save(self, *args, **kwargs):
        if not self.code_sku:
            base_ref = self.produit.code or str(self.produit.id)
            self.code_sku = f"{base_ref}-{self.nom[:3].upper()}-{self.valeur[:5].upper()}"
        super().save(*args, **kwargs)

    def prix_total(self):
        return self.produit.prix_ht + self.prix_supplement

    def prix_total_ttc(self):
        return self.prix_total() * (1 + self.produit.tva / 100)

    def stock_insuffisant(self):
        return self.stock <= self.stock_minimum

    # Propriété pour compatibilité avec l'ancien code
    @property
    def type_variante(self):
        return self.nom

    @property
    def reference(self):
        return self.code_sku

class MouvementStock(models.Model):
    TYPE_CHOICES = (
        ('entree', 'Entrée'),
        ('sortie', 'Sortie'),
        ('ajustement', 'Ajustement'),
    )

    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name='mouvements')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    quantite = models.IntegerField()
    date = models.DateTimeField(auto_now_add=True)
    utilisateur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    commentaire = models.TextField(blank=True)
    reference = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name = _('Mouvement de stock')
        verbose_name_plural = _('Mouvements de stock')
        ordering = ['-date']

    def __str__(self):
        return f"{self.type} - {self.produit.nom} ({self.quantite})"

    def save(self, *args, **kwargs):
        if self.type == 'entree':
            self.produit.stock_actuel += self.quantite
        elif self.type == 'sortie':
            self.produit.stock_actuel -= self.quantite
        self.produit.save()
        super().save(*args, **kwargs)

class Panier(models.Model):
    utilisateur = models.OneToOneField(User, on_delete=models.CASCADE)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Panier de {self.utilisateur.username}"

    @property
    def total_ht(self):
        return sum(item.sous_total_ht for item in self.items.all())

    @property
    def total_tva(self):
        return sum(item.sous_total_tva for item in self.items.all())

    @property
    def total_ttc(self):
        return sum(item.sous_total_ttc for item in self.items.all())

    @property
    def nombre_articles(self):
        return sum(item.quantite for item in self.items.all())

class ItemPanier(models.Model):
    panier = models.ForeignKey(Panier, related_name='items', on_delete=models.CASCADE)
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)
    quantite = models.PositiveIntegerField(default=1)
    date_ajout = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('panier', 'produit')

    def __str__(self):
        return f"{self.quantite} x {self.produit.nom}"

    @property
    def sous_total_ht(self):
        return self.produit.prix_ht * self.quantite

    @property
    def sous_total_tva(self):
        return self.produit.tva * self.quantite

    @property
    def sous_total_ttc(self):
        return self.produit.prix_ttc * self.quantite

class Commande(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('en_cours', 'En cours'),
        ('complete', 'Complétée'),
        ('annulee', 'Annulée'),
    ]
    
    METHODE_PAIEMENT_CHOICES = [
        ('especes', 'Espèces'),
        ('carte', 'Carte bancaire'),
        ('cheque', 'Chèque'),
        ('virement', 'Virement'),
    ]
    
    numero = models.CharField(max_length=20, unique=True)
    client = models.ForeignKey('Client', on_delete=models.CASCADE, related_name='commandes', null=True, blank=True)
    date_commande = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    methode_paiement = models.CharField(max_length=20, choices=METHODE_PAIEMENT_CHOICES)
    montant_total = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-date_commande']
        verbose_name = 'Commande'
        verbose_name_plural = 'Commandes'
    
    def __str__(self):
        return f'Commande #{self.numero} - {self.client.nom}'
    
    def save(self, *args, **kwargs):
        if not self.numero:
            # Générer un numéro de commande unique
            last_commande = Commande.objects.order_by('-id').first()
            if last_commande:
                last_num = int(last_commande.numero.split('-')[1])
                self.numero = f'CMD-{str(last_num + 1).zfill(6)}'
            else:
                self.numero = 'CMD-000001'
        super().save(*args, **kwargs)
    
    def get_statut_display(self):
        return dict(self.STATUT_CHOICES).get(self.statut, self.statut)
    
    def get_methode_paiement_display(self):
        return dict(self.METHODE_PAIEMENT_CHOICES).get(self.methode_paiement, self.methode_paiement)
    
    def get_items(self):
        return self.items.all()
    
    def get_total_items(self):
        return sum(item.quantite for item in self.items.all())
    
    def get_total_tva(self):
        return sum(item.get_tva() for item in self.items.all())
    
    def get_total_ht(self):
        return sum(item.get_total_ht() for item in self.items.all())
    
    def get_total_ttc(self):
        return sum(item.get_total_ttc() for item in self.items.all())

class  CommandeItem(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='items')
    produit = models.ForeignKey('Produit', on_delete=models.CASCADE)
    quantite = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    tva = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('20.00'))
    
    class Meta:
        verbose_name = 'Article de commande'
        verbose_name_plural = 'Articles de commande'
    
    def __str__(self):
        return f'{self.produit.nom} x {self.quantite}'
    
    def get_total_ht(self):
        return self.quantite * self.prix_unitaire
    
    def get_tva(self):
        return self.get_total_ht() * (self.tva / Decimal('100'))
    
    def get_total_ttc(self):
        return self.get_total_ht() + self.get_tva()

class Paiement(models.Model):
    METHODES_PAIEMENT = [
        ('carte', 'Carte bancaire'),
        ('paypal', 'PayPal'),
        ('orange', 'Orange Money'),
        ('mtn', 'MTN Mobile Money'),
        ('moov', 'Moov Money'),
        ('wave', 'Wave'),
    ]
    
    STATUTS = [
        ('en_attente', 'En attente'),
        ('en_cours', 'En cours'),
        ('reussi', 'Réussi'),
        ('echoue', 'Échoué'),
        ('annule', 'Annulé'),
    ]
    
    commande = models.OneToOneField(Commande, on_delete=models.CASCADE, related_name='paiement')
    methode = models.CharField(max_length=20, choices=METHODES_PAIEMENT)
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    statut = models.CharField(max_length=20, choices=STATUTS, default='en_attente')
    reference = models.CharField(max_length=100, unique=True)
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_mise_a_jour = models.DateTimeField(auto_now=True)
    details = models.JSONField(default=dict, blank=True)
    
    class Meta:
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"
        ordering = ['-date_creation']
    
    def __str__(self):
        return f"Paiement {self.reference} - {self.get_methode_display()}"
    
    def generer_reference(self):
        """Génère une référence unique pour le paiement"""
        prefix = {
            'carte': 'CB',
            'paypal': 'PP',
            'orange': 'OM',
            'mtn': 'MTN',
            'moov': 'MOOV',
            'wave': 'WV'
        }.get(self.methode, 'PAY')
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"{prefix}-{timestamp}-{random_str}"
    
    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = self.generer_reference()
        super().save(*args, **kwargs)
    
    def mettre_a_jour_statut(self, nouveau_statut, transaction_id=None, details=None):
        """Met à jour le statut du paiement et les détails associés"""
        self.statut = nouveau_statut
        if transaction_id:
            self.transaction_id = transaction_id
        if details:
            self.details.update(details)
        self.save()
        
        # Mettre à jour le statut de la commande si nécessaire
        if nouveau_statut == 'reussi':
            self.commande.statut = 'confirmee'
            self.commande.save()
        elif nouveau_statut == 'echoue':
            self.commande.statut = 'annulee'
            self.commande.save()

class Notification(models.Model):
    TYPE_CHOICES = (
        ('stock', 'Alerte stock'),
        ('commande', 'Nouvelle commande'),
        ('paiement', 'Paiement reçu'),
        ('livraison', 'Mise à jour livraison'),
    )

    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    titre = models.CharField(max_length=200)
    message = models.TextField()
    lu = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)
    lien = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = _('Notification')
        verbose_name_plural = _('Notifications')
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.titre} - {self.utilisateur.username}"

class Stock(models.Model):
    produit = models.OneToOneField(Produit, on_delete=models.CASCADE, related_name='stock_info')
    quantite = models.IntegerField(default=0)
    seuil_alerte = models.IntegerField(default=10)
    date_derniere_mise_a_jour = models.DateTimeField(auto_now=True)
    alerte_envoyee = models.BooleanField(default=False)

    def __str__(self):
        return f"Stock de {self.produit.nom}: {self.quantite}"

    class Meta:
        verbose_name = _('Stock')
        verbose_name_plural = _('Stocks')

    def verifier_alerte_stock(self):
        if self.quantite <= self.seuil_alerte and not self.alerte_envoyee:
            # Créer une notification pour les administrateurs
            for admin in User.objects.filter(is_staff=True):
                Notification.objects.create(
                    utilisateur=admin,
                    message=f"Stock bas pour {self.produit.nom} : {self.quantite} unités restantes"
                )
                
                # Envoyer un email aux administrateurs
                context = {
                    'produit': self.produit,
                    'quantite': self.quantite,
                    'seuil': self.seuil_alerte
                }
                message = render_to_string('core/emails/alerte_stock.html', context)
                
                send_mail(
                    subject=f'Alerte Stock - {self.produit.nom}',
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[admin.email],
                    html_message=message
                )
            
            self.alerte_envoyee = True
            self.save()

    def decrementer_stock(self, quantite):
        if self.quantite >= quantite:
            self.quantite -= quantite
            self.save()
            self.verifier_alerte_stock()
            return True
        return False

class Plan(models.Model):
    PERIOD_CHOICES = [
        ('monthly', 'Mensuel'),
        ('yearly', 'Annuel'),
    ]
    
    nom = models.CharField(max_length=100)
    description = models.TextField()
    prix = models.DecimalField(max_digits=10, decimal_places=2)
    periode = models.CharField(max_length=10, choices=PERIOD_CHOICES)
    stripe_price_id = models.CharField(max_length=100)
    stripe_product_id = models.CharField(max_length=100)
    actif = models.BooleanField(default=True)
    
    class Meta:
        verbose_name = _('Plan')
        verbose_name_plural = _('Plans')
    
    def __str__(self):
        return f"{self.nom} ({self.get_periode_display()})"

class Abonnement(models.Model):
    STATUT_CHOICES = [
        ('actif', 'Actif'),
        ('inactif', 'Inactif'),
        ('en_attente', 'En attente'),
        ('annule', 'Annulé'),
        ('expire', 'Expiré'),
    ]
    
    utilisateur = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='abonnement')
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='inactif')
    date_debut = models.DateTimeField(null=True, blank=True)
    date_fin = models.DateTimeField(null=True, blank=True)
    stripe_customer_id = models.CharField(max_length=100, blank=True)
    stripe_subscription_id = models.CharField(max_length=100, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Abonnement')
        verbose_name_plural = _('Abonnements')
    
    def __str__(self):
        return f"Abonnement de {self.utilisateur.username} - {self.plan.nom}"
    
    def est_actif(self):
        return self.statut == 'actif' and self.date_fin > timezone.now()
    
    def creer_customer_stripe(self):
        if not self.stripe_customer_id:
            customer = stripe.Customer.create(
                email=self.utilisateur.email,
                name=self.utilisateur.username,
                metadata={
                    'user_id': self.utilisateur.id
                }
            )
            self.stripe_customer_id = customer.id
            self.save()
    
    def creer_abonnement_stripe(self):
        self.creer_customer_stripe()
        
        subscription = stripe.Subscription.create(
            customer=self.stripe_customer_id,
            items=[{'price': self.plan.stripe_price_id}],
            payment_behavior='default_incomplete',
            expand=['latest_invoice.payment_intent'],
        )
        
        self.stripe_subscription_id = subscription.id
        self.statut = 'en_attente'
        self.save()
        
        return subscription
    
    def annuler_abonnement(self):
        if self.stripe_subscription_id:
            stripe.Subscription.delete(self.stripe_subscription_id)
            self.statut = 'annule'
            self.save()
    
    def mettre_a_jour_statut(self, statut_stripe):
        statut_map = {
            'active': 'actif',
            'incomplete': 'en_attente',
            'incomplete_expired': 'expire',
            'canceled': 'annule',
            'unpaid': 'inactif'
        }
        
        self.statut = statut_map.get(statut_stripe, 'inactif')
        self.save()

class Facture(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('envoyee', 'Envoyée'),
        ('payee', 'Payée'),
        ('annulee', 'Annulée')
    ]
    
    numero = models.CharField(max_length=50, unique=True)
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='factures')
    date_emission = models.DateTimeField(auto_now_add=True)
    date_echeance = models.DateTimeField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    montant_ht = models.DecimalField(max_digits=10, decimal_places=2)
    tva = models.DecimalField(max_digits=10, decimal_places=2)
    montant_ttc = models.DecimalField(max_digits=10, decimal_places=2)
    fichier_pdf = models.FileField(upload_to='factures/', null=True, blank=True)
    email_envoye = models.BooleanField(default=False)
    
    class Meta:
        verbose_name = _('Facture')
        verbose_name_plural = _('Factures')
        ordering = ['-date_emission']
    
    def __str__(self):
        return f"Facture {self.numero}"
    
    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = f"FAC-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)
    
    def calculer_montants(self):
        self.montant_ht = self.commande.montant_ht
        self.tva = self.commande.tva
        self.montant_ttc = self.commande.montant_ttc
        self.save()
    
    def envoyer_par_email(self):
        if not self.email_envoye and self.commande.client.email:
            context = {
                'facture': self,
                'commande': self.commande,
                'client': self.commande.client
            }
            html_message = render_to_string('core/emails/facture.html', context)
            
            
            send_mail(
                subject=f'Facture {self.numero} - iRetailPro',
                message=f'Veuillez trouver ci-joint votre facture {self.numero}',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[self.commande.client.email],
                html_message=html_message
            )
            
            self.email_envoye = True
            self.save()

@receiver(post_save, sender=Commande)
def creer_facture(sender, instance, created, **kwargs):
    if created:
        Facture.objects.create(
            commande=instance,
            date_echeance=timezone.now() + timezone.timedelta(days=30),
            montant_ht=instance.montant_ht,
            tva=instance.tva,
            montant_ttc=instance.montant_ttc
        )

class ConfigurationNotification(models.Model):
    utilisateur = models.OneToOneField(User, on_delete=models.CASCADE)
    
    # Notifications par email
    email_stock = models.BooleanField(default=True)
    email_commandes = models.BooleanField(default=True)
    email_paiements = models.BooleanField(default=True)
    email_retours = models.BooleanField(default=True)
    
    # Notifications SMS
    sms_stock = models.BooleanField(default=False)
    sms_commandes = models.BooleanField(default=False)
    sms_paiements = models.BooleanField(default=False)
    sms_retours = models.BooleanField(default=False)
    
    # Notifications internes
    notif_stock = models.BooleanField(default=True)
    notif_commandes = models.BooleanField(default=True)
    notif_paiements = models.BooleanField(default=True)
    notif_retours = models.BooleanField(default=True)
    
    # Seuils d'alerte
    seuil_stock = models.IntegerField(default=20)  # Pourcentage
    seuil_paiement = models.DecimalField(max_digits=10, decimal_places=2, default=1000)  # Montant minimum en euros
    
    class Meta:
        verbose_name = "Configuration des notifications"
        verbose_name_plural = "Configurations des notifications"

@receiver(post_save, sender=Produit)
def generer_qr_code_produit(sender, instance, created, **kwargs):
    """Génère automatiquement le QR code lors de la création d'un produit"""
    if created or not instance.qr_code:
        instance.generer_qr_code()

class Promotion(models.Model):
    TYPE_CHOICES = (
        ('pourcentage', 'Pourcentage'),
        ('montant_fixe', 'Montant fixe'),
        ('gratuit', 'Produit gratuit'),
        ('lot', 'Achetez X, obtenez Y'),
    )

    STATUT_CHOICES = (
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('planifiee', 'Planifiée'),
        ('terminee', 'Terminée'),
    )

    nom = models.CharField(max_length=200)
    description = models.TextField()
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    valeur = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    date_debut = models.DateTimeField()
    date_fin = models.DateTimeField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='planifiee')
    code_promo = models.CharField(max_length=50, unique=True, blank=True)
    montant_minimum = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    montant_maximum = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    nombre_utilisations = models.IntegerField(default=0)
    nombre_utilisations_max = models.IntegerField(null=True, blank=True)
    produits = models.ManyToManyField(Produit, blank=True, related_name='promotions')
    utilisateurs = models.ManyToManyField(User, blank=True, related_name='promotions')
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Promotion')
        verbose_name_plural = _('Promotions')
        ordering = ['-date_debut']

    def __str__(self):
        return f"{self.nom} ({self.get_type_display()})"

    def est_valide(self):
        """Vérifie si la promotion est valide"""
        maintenant = timezone.now()
        return (
            self.statut == 'active' and
            self.date_debut <= maintenant <= self.date_fin and
            (self.nombre_utilisations_max is None or 
             self.nombre_utilisations < self.nombre_utilisations_max)
        )

    def calculer_reduction(self, montant):
        """Calcule la réduction à appliquer"""
        if not self.est_valide() or montant < self.montant_minimum:
            return 0

        if self.type == 'pourcentage':
            reduction = montant * (self.valeur / 100)
        elif self.type == 'montant_fixe':
            reduction = self.valeur
        elif self.type == 'gratuit':
            reduction = montant
        elif self.type == 'lot':
            # Logique spécifique pour les promotions de type lot
            reduction = 0
        else:
            reduction = 0

        if self.montant_maximum:
            reduction = min(reduction, self.montant_maximum)

        return reduction

    def appliquer_promotion(self, commande):
        """Applique la promotion à une commande"""
        if not self.est_valide():
            return False

        # Vérifier si la commande est éligible
        if commande.montant_ht < self.montant_minimum:
            return False

        # Vérifier si les produits de la commande sont éligibles
        produits_commande = {ligne.produit for ligne in commande.items.all()}
        if self.produits.exists() and not self.produits.filter(id__in=produits_commande).exists():
            return False

        # Appliquer la réduction
        reduction = self.calculer_reduction(commande.total_ht)
        if reduction > 0:
            commande.montant_ht -= reduction
            commande.total_ttc = commande.montant_ht + commande.tva
            commande.save()

            # Incrémenter le compteur d'utilisations
            self.nombre_utilisations += 1
            self.save()

            return True

        return False

    def generer_code_promo(self):
        """Génère un code promo unique"""
        if not self.code_promo:
            while True:
                code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
                if not Promotion.objects.filter(code_promo=code).exists():
                    self.code_promo = code
                    self.save()
                    break
        return self.code_promo

class FraisLivraison(models.Model):
    TYPE_CHOICES = (
        ('fixe', 'Montant fixe'),
        ('pourcentage', 'Pourcentage du panier'),
        ('par_zone', 'Par zone géographique'),
    )

    nom = models.CharField(max_length=100)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    montant_minimum = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    montant_maximum = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    zones = models.JSONField(null=True, blank=True)  # Pour le type 'par_zone'
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Frais de livraison')
        verbose_name_plural = _('Frais de livraison')
        ordering = ['nom']

    def __str__(self):
        return f"{self.nom} ({self.get_type_display()})"

    def calculer_frais(self, montant_panier, code_postal=None):
        """Calcule les frais de livraison en fonction du type et du montant du panier"""
        if not self.actif:
            return 0

        if montant_panier < self.montant_minimum:
            return 0

        if self.type == 'fixe':
            frais = self.montant
        elif self.type == 'pourcentage':
            frais = montant_panier * (self.montant / 100)
        elif self.type == 'par_zone' and code_postal and self.zones:
            # Rechercher la zone correspondante au code postal
            for zone in self.zones:
                if code_postal in zone['codes_postaux']:
                    frais = zone['montant']
                    break
            else:
                frais = self.montant  # Montant par défaut si zone non trouvée
        else:
            frais = 0

        if self.montant_maximum:
            frais = min(frais, self.montant_maximum)

        return frais

class ProgrammeFidelite(models.Model):
    """Programme de fidélité pour les clients"""
    nom = models.CharField(max_length=100)
    description = models.TextField()
    points_par_euro = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    montant_minimum = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    date_debut = models.DateTimeField()
    date_fin = models.DateTimeField(null=True, blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Programme de fidélité')
        verbose_name_plural = _('Programmes de fidélité')

    def __str__(self):
        return self.nom

class CarteFidelite(models.Model):
    """Carte de fidélité d'un client"""
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cartes_fidelite')
    programme = models.ForeignKey(ProgrammeFidelite, on_delete=models.CASCADE)
    numero = models.CharField(max_length=50, unique=True)
    points_actuels = models.IntegerField(default=0)
    points_cumules = models.IntegerField(default=0)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    date_expiration = models.DateTimeField(null=True, blank=True)
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = _('Carte de fidélité')
        verbose_name_plural = _('Cartes de fidélité')

    def __str__(self):
        return f"Carte {self.numero} - {self.client.username}"

    def ajouter_points(self, montant_achat):
        """Ajoute des points en fonction du montant de l'achat"""
        if montant_achat >= self.programme.montant_minimum:
            points = int(montant_achat * self.programme.points_par_euro)
            self.points_actuels += points
            self.points_cumules += points
            self.save()
            return points
        return 0

    def utiliser_points(self, points):
        """Utilise des points de la carte"""
        if points <= self.points_actuels:
            self.points_actuels -= points
            self.save()
            return True
        return False

class TransactionPoints(models.Model):
    """Transaction de points de fidélité"""
    TYPE_CHOICES = (
        ('acquisition', 'Acquisition'),
        ('utilisation', 'Utilisation'),
        ('expiration', 'Expiration'),
        ('annulation', 'Annulation'),
    )

    carte = models.ForeignKey(CarteFidelite, on_delete=models.CASCADE, related_name='transactions')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    points = models.IntegerField()
    commande = models.ForeignKey(Commande, on_delete=models.SET_NULL, null=True, blank=True)
    date = models.DateTimeField(auto_now_add=True)
    commentaire = models.TextField(blank=True)

    class Meta:
        verbose_name = _('Transaction de points')
        verbose_name_plural = _('Transactions de points')
        ordering = ['-date']

    def __str__(self):
        return f"{self.get_type_display()} - {self.points} points"

class Recompense(models.Model):
    """Récompense disponible contre des points"""
    programme = models.ForeignKey(ProgrammeFidelite, on_delete=models.CASCADE, related_name='recompenses')
    nom = models.CharField(max_length=100)
    description = models.TextField()
    points_requis = models.IntegerField()
    valeur = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField(null=True, blank=True)
    date_debut = models.DateTimeField()
    date_fin = models.DateTimeField(null=True, blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Récompense')
        verbose_name_plural = _('Récompenses')

    def __str__(self):
        return f"{self.nom} - {self.points_requis} points"

    def est_disponible(self):
        """Vérifie si la récompense est disponible"""
        maintenant = timezone.now()
        return (
            self.actif and
            self.date_debut <= maintenant and
            (self.date_fin is None or self.date_fin >= maintenant) and
            (self.stock is None or self.stock > 0)
        )

class EchangeRecompense(models.Model):
    """Échange de points contre une récompense"""
    STATUT_CHOICES = (
        ('en_attente', 'En attente'),
        ('valide', 'Validé'),
        ('refuse', 'Refusé'),
        ('annule', 'Annulé'),
    )

    carte = models.ForeignKey(CarteFidelite, on_delete=models.CASCADE, related_name='echanges')
    recompense = models.ForeignKey(Recompense, on_delete=models.CASCADE)
    points_utilises = models.IntegerField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    date_echange = models.DateTimeField(auto_now_add=True)
    date_validation = models.DateTimeField(null=True, blank=True)
    commentaire = models.TextField(blank=True)

    class Meta:
        verbose_name = _('Échange de récompense')
        verbose_name_plural = _('Échanges de récompenses')
        ordering = ['-date_echange']

    def __str__(self):
        return f"Échange {self.recompense.nom} - {self.carte.client.username}"

    def valider(self):
        """Valide l'échange de récompense"""
        if self.statut == 'en_attente':
            self.statut = 'valide'
            self.date_validation = timezone.now()
            self.save()
            
            # Mettre à jour le stock de la récompense
            if self.recompense.stock is not None:
                self.recompense.stock -= 1
                self.recompense.save()
            
            return True
        return False

    def refuser(self, commentaire=''):
        """Refuse l'échange de récompense"""
        if self.statut == 'en_attente':
            self.statut = 'refuse'
            self.commentaire = commentaire
            self.save()
            
            # Rembourser les points
            self.carte.points_actuels += self.points_utilises
            self.carte.save()
            
            return True
        return False

class Avis(models.Model):
    """Avis client sur un produit"""
    STATUT_CHOICES = (
        ('en_attente', 'En attente'),
        ('approuve', 'Approuvé'),
        ('rejete', 'Rejeté'),
    )

    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='avis')
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name='avis')
    note = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    commentaire = models.TextField()
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    reponse = models.TextField(blank=True)
    date_reponse = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _('Avis')
        verbose_name_plural = _('Avis')
        ordering = ['-date_creation']

    def __str__(self):
        return f"Avis de {self.client.username} sur {self.produit.nom}"

    def approuver(self):
        """Approuve l'avis"""
        if self.statut == 'en_attente':
            self.statut = 'approuve'
            self.save()
            return True
        return False

    def rejeter(self):
        """Rejette l'avis"""
        if self.statut == 'en_attente':
            self.statut = 'rejete'
            self.save()
            return True
        return False

    def repondre(self, reponse):
        """Ajoute une réponse à l'avis"""
        self.reponse = reponse
        self.date_reponse = timezone.now()
        self.save()
        return True

class Retour(models.Model):
    STATUT_CHOICES = (
        ('en_attente', 'En attente'),
        ('valide', 'Validé'),
        ('refuse', 'Refusé'),
        ('annule', 'Annulé'),
    )

    TYPE_TRAITEMENT_CHOICES = (
        ('remboursement', 'Remboursement'),
        ('echange', 'Échange'),
        ('avoir', 'Avoir'),
    )

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='retours')
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='retours')
    date_demande = models.DateTimeField(auto_now_add=True)
    date_traitement = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    type_traitement = models.CharField(max_length=20, choices=TYPE_TRAITEMENT_CHOICES, null=True, blank=True)
    motif = models.TextField()
    commentaire = models.TextField(blank=True)
    montant_rembourse = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    numero_avoir = models.CharField(max_length=50, blank=True)
    date_remboursement = models.DateTimeField(null=True, blank=True)
    traite_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='retours_traites')

    class Meta:
        verbose_name = _('Retour')
        verbose_name_plural = _('Retours')
        ordering = ['-date_demande']

    def __str__(self):
        return f"Retour #{self.id} - {self.commande.numero}"

    def valider(self, type_traitement, montant_rembourse=None, numero_avoir=None, traite_par=None):
        """Valide un retour et met à jour le stock"""
        if self.statut == 'en_attente':
            self.statut = 'valide'
            self.type_traitement = type_traitement
            self.date_traitement = timezone.now()
            self.traite_par = traite_par

            if type_traitement == 'remboursement':
                self.montant_rembourse = montant_rembourse
                self.date_remboursement = timezone.now()
            elif type_traitement == 'avoir':
                self.numero_avoir = numero_avoir

            # Mettre à jour le stock
            for ligne in self.commande.items.all():
                mouvement = MouvementStock.objects.create(
                    produit=ligne.produit,
                    type='entree',
                    quantite=ligne.quantite,
                    commentaire=f'Retour commande {self.commande.numero}',
                    utilisateur=traite_par
                )

            self.save()
            return True
        return False

    def refuser(self, commentaire, traite_par=None):
        """Refuse un retour"""
        if self.statut == 'en_attente':
            self.statut = 'refuse'
            self.commentaire = commentaire
            self.date_traitement = timezone.now()
            self.traite_par = traite_par
            self.save()
            return True
        return False

    def annuler(self):
        """Annule un retour"""
        if self.statut == 'en_attente':
            self.statut = 'annule'
            self.date_traitement = timezone.now()
            self.save()
            return True
        return False

class RetourLigne(models.Model):
    retour = models.ForeignKey(Retour, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT)
    quantite = models.PositiveIntegerField()
    raison = models.CharField(max_length=200)
    etat = models.CharField(max_length=50, choices=[
        ('neuf', 'Neuf'),
        ('utilise', 'Utilisé'),
        ('endommage', 'Endommagé')
    ])
    commentaire = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.produit.nom} - {self.quantite} unités"

    class Meta:
        verbose_name = _('Ligne de retour')
        verbose_name_plural = _('Lignes de retour')

class Rapport(models.Model):
    TYPE_CHOICES = (
        ('ventes', 'Rapport de ventes'),
        ('stock', 'Rapport de stock'),
        ('financier', 'Rapport financier'),
        ('client', 'Rapport client'),
    )

    FORMAT_CHOICES = (
        ('pdf', 'PDF'),
        ('excel', 'Excel'),
        ('csv', 'CSV'),
    )

    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    titre = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    date_debut = models.DateTimeField()
    date_fin = models.DateTimeField()
    format = models.CharField(max_length=10, choices=FORMAT_CHOICES, default='pdf')
    fichier = models.FileField(upload_to='rapports/', null=True, blank=True)
    parametres = models.JSONField(null=True, blank=True)  # Pour stocker les filtres et options
    cree_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Rapport')
        verbose_name_plural = _('Rapports')
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.get_type_display()} - {self.titre}"

class RapportVentes(models.Model):
    rapport = models.OneToOneField(Rapport, on_delete=models.CASCADE, related_name='donnees_ventes')
    total_ventes = models.DecimalField(max_digits=12, decimal_places=2)
    nombre_commandes = models.IntegerField()
    moyenne_panier = models.DecimalField(max_digits=10, decimal_places=2)
    produits_vendus = models.JSONField()  # Liste des produits vendus avec quantités
    clients_actifs = models.IntegerField()
    nouveaux_clients = models.IntegerField()
    taux_conversion = models.DecimalField(max_digits=5, decimal_places=2)
    taux_retour = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        verbose_name = _('Données de rapport de ventes')
        verbose_name_plural = _('Données de rapports de ventes')

class RapportStock(models.Model):
    rapport = models.OneToOneField(Rapport, on_delete=models.CASCADE, related_name='donnees_stock')
    valeur_stock = models.DecimalField(max_digits=12, decimal_places=2)
    nombre_produits = models.IntegerField()
    produits_faible_stock = models.JSONField()  # Liste des produits en alerte
    mouvements_stock = models.JSONField()  # Historique des mouvements
    taux_rotation = models.DecimalField(max_digits=5, decimal_places=2)
    produits_perimes = models.JSONField(null=True, blank=True)
    produits_plus_vendus = models.JSONField()
    produits_moins_vendus = models.JSONField()

    class Meta:
        verbose_name = _('Données de rapport de stock')
        verbose_name_plural = _('Données de rapports de stock')

class RapportFinancier(models.Model):
    rapport = models.OneToOneField(Rapport, on_delete=models.CASCADE, related_name='donnees_financieres')
    chiffre_affaires = models.DecimalField(max_digits=12, decimal_places=2)
    marge_brute = models.DecimalField(max_digits=12, decimal_places=2)
    taux_marge = models.DecimalField(max_digits=5, decimal_places=2)
    frais_livraison = models.DecimalField(max_digits=10, decimal_places=2)
    remises_appliquees = models.DecimalField(max_digits=10, decimal_places=2)
    montant_tva = models.DecimalField(max_digits=10, decimal_places=2)
    montant_retours = models.DecimalField(max_digits=10, decimal_places=2)
    resultat_net = models.DecimalField(max_digits=12, decimal_places=2)
    evolution_ca = models.DecimalField(max_digits=5, decimal_places=2)  # Pourcentage d'évolution

    class Meta:
        verbose_name = _('Données de rapport financier')
        verbose_name_plural = _('Données de rapports financiers')

class ConfigurationGenerale(models.Model):
    """Configuration générale de la boutique"""
    nom_boutique = models.CharField(max_length=100, default="iRetailPro")
    logo = models.ImageField(upload_to='config/', null=True, blank=True)
    adresse = models.TextField()
    telephone = models.CharField(max_length=20)
    email = models.EmailField()
    site_web = models.URLField(blank=True)
    fuseau_horaire = models.CharField(max_length=50, default="UTC")
    devise = models.CharField(max_length=3, default="EUR")
    langue = models.CharField(max_length=10, default="fr")
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Configuration générale')
        verbose_name_plural = _('Configurations générales')

    def __str__(self):
        return f"Configuration de {self.nom_boutique}"

    def save(self, *args, **kwargs):
        old_values = kwargs.pop('old_values', {})
        super().save(*args, **kwargs)
        if old_values:
            # Mettre à jour le journal avec les anciennes valeurs
            JournalConfiguration.objects.filter(
                type='generale',
                utilisateur__isnull=True
            ).update(anciennes_valeurs=old_values)

class ConfigurationPaiement(models.Model):
    """Configuration des moyens de paiement"""
    stripe_actif = models.BooleanField(default=False)
    stripe_cle_publique = models.CharField(max_length=100, blank=True)
    stripe_cle_secrete = models.CharField(max_length=100, blank=True)
    paypal_actif = models.BooleanField(default=False)
    paypal_client_id = models.CharField(max_length=100, blank=True)
    paypal_secret = models.CharField(max_length=100, blank=True)
    mobile_money_actif = models.BooleanField(default=False)
    mobile_money_providers = models.JSONField(default=list, blank=True)
    tva_par_defaut = models.DecimalField(max_digits=4, decimal_places=2, default=20.00)
    frais_transaction = models.DecimalField(max_digits=4, decimal_places=2, default=0.00)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Configuration des paiements')
        verbose_name_plural = _('Configurations des paiements')

    def __str__(self):
        return "Configuration des paiements"

    def save(self, *args, **kwargs):
        old_values = kwargs.pop('old_values', {})
        super().save(*args, **kwargs)
        if old_values:
            # Mettre à jour le journal avec les anciennes valeurs
            JournalConfiguration.objects.filter(
                type='paiement',
                utilisateur__isnull=True
            ).update(anciennes_valeurs=old_values)

class ConfigurationEmail(models.Model):
    """Configuration des paramètres email"""
    serveur_smtp = models.CharField(max_length=100)
    port_smtp = models.IntegerField(default=587)
    utilisateur_smtp = models.CharField(max_length=100)
    mot_de_passe_smtp = models.CharField(max_length=100)
    email_expediteur = models.EmailField()
    nom_expediteur = models.CharField(max_length=100)
    utiliser_tls = models.BooleanField(default=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Configuration email')
        verbose_name_plural = _('Configurations email')

    def __str__(self):
        return f"Configuration email - {self.email_expediteur}"

    def save(self, *args, **kwargs):
        old_values = kwargs.pop('old_values', {})
        super().save(*args, **kwargs)
        if old_values:
            # Mettre à jour le journal avec les anciennes valeurs
            JournalConfiguration.objects.filter(
                type='email',
                utilisateur__isnull=True
            ).update(anciennes_valeurs=old_values)

class ModeleEmail(models.Model):
    """Modèles d'emails personnalisables"""
    TYPE_CHOICES = (
        ('commande_confirmation', 'Confirmation de commande'),
        ('commande_expedition', 'Commande expédiée'),
        ('commande_livraison', 'Commande livrée'),
        ('alerte_stock', 'Alerte de stock'),
        ('reinitialisation_mdp', 'Réinitialisation de mot de passe'),
        ('bienvenue', 'Email de bienvenue'),
        ('facture', 'Facture'),
    )

    type = models.CharField(max_length=50, choices=TYPE_CHOICES, unique=True)
    sujet = models.CharField(max_length=200)
    corps = models.TextField()
    variables_disponibles = models.JSONField(default=list, blank=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Modèle d\'email')
        verbose_name_plural = _('Modèles d\'emails')

    def __str__(self):
        return self.get_type_display()

    def save(self, *args, **kwargs):
        old_values = kwargs.pop('old_values', {})
        super().save(*args, **kwargs)
        if old_values:
            # Mettre à jour le journal avec les anciennes valeurs
            JournalConfiguration.objects.filter(
                type='modele_email',
                utilisateur__isnull=True
            ).update(anciennes_valeurs=old_values)

class ConfigurationSecurite(models.Model):
    two_factor_authentication_active = models.BooleanField(default=True, verbose_name="Activer l'authentification à deux facteurs (2FA)")
    force_2fa_for_staff = models.BooleanField(default=False, verbose_name="Forcer la 2FA pour les administrateurs")
    
    password_min_length = models.PositiveIntegerField(default=8, verbose_name="Longueur minimale du mot de passe")
    password_require_uppercase = models.BooleanField(default=True, verbose_name="Exiger une majuscule")
    password_require_lowercase = models.BooleanField(default=True, verbose_name="Exiger une minuscule")
    password_require_number = models.BooleanField(default=True, verbose_name="Exiger un chiffre")
    password_require_special_char = models.BooleanField(default=False, verbose_name="Exiger un caractère spécial")

    def __str__(self):
        return "Configuration de la Sécurité"

    class Meta:
        verbose_name = "Configuration de la Sécurité"
        verbose_name_plural = "Configurations de Sécurité"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

class JournalConfiguration(models.Model):
    """Journal des modifications de configuration"""
    TYPE_CHOICES = (
        ('generale', 'Configuration générale'),
        ('paiement', 'Configuration des paiements'),
        ('email', 'Configuration email'),
        ('securite', 'Configuration de sécurité'),
        ('modele_email', 'Modèle d\'email'),
    )

    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    utilisateur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    date_modification = models.DateTimeField(auto_now_add=True)
    anciennes_valeurs = models.JSONField(null=True, blank=True)
    nouvelles_valeurs = models.JSONField(null=True, blank=True)
    commentaire = models.TextField(blank=True)

    class Meta:
        verbose_name = _('Journal de configuration')
        verbose_name_plural = _('Journaux de configuration')
        ordering = ['-date_modification']

    def __str__(self):
        return f"{self.get_type_display()} - {self.date_modification}"

@receiver(post_save, sender=ConfigurationGenerale)
def journaliser_configuration_generale(sender, instance, created, **kwargs):
    """Enregistre les modifications de la configuration générale dans le journal"""
    if not created:  # Ne pas journaliser la création initiale
        JournalConfiguration.objects.create(
            type='generale',
            utilisateur=None,  # L'utilisateur sera défini dans la vue
            anciennes_valeurs=kwargs.get('old_values', {}),
            nouvelles_valeurs={
                'nom_boutique': instance.nom_boutique,
                'adresse': instance.adresse,
                'telephone': instance.telephone,
                'email': instance.email,
                'site_web': instance.site_web,
                'fuseau_horaire': instance.fuseau_horaire,
                'devise': instance.devise,
                'langue': instance.langue,
            },
            commentaire='Mise à jour de la configuration générale'
        )

@receiver(post_save, sender=ConfigurationPaiement)
def journaliser_configuration_paiement(sender, instance, created, **kwargs):
    """Enregistre les modifications de la configuration des paiements dans le journal"""
    if not created:
        JournalConfiguration.objects.create(
            type='paiement',
            utilisateur=None,
            anciennes_valeurs=kwargs.get('old_values', {}),
            nouvelles_valeurs={
                'stripe_actif': instance.stripe_actif,
                'stripe_cle_publique': instance.stripe_cle_publique,
                'stripe_cle_secrete': instance.stripe_cle_secrete,
                'paypal_actif': instance.paypal_actif,
                'paypal_client_id': instance.paypal_client_id,
                'paypal_secret': instance.paypal_secret,
                'mobile_money_actif': instance.mobile_money_actif,
                'mobile_money_providers': instance.mobile_money_providers,
                'tva_par_defaut': instance.tva_par_defaut,
                'frais_transaction': instance.frais_transaction,
            },
            commentaire='Mise à jour de la configuration des paiements'
        )

@receiver(post_save, sender=ConfigurationEmail)
def journaliser_configuration_email(sender, instance, created, **kwargs):
    """Enregistre les modifications de la configuration email dans le journal"""
    if not created:
        JournalConfiguration.objects.create(
            type='email',
            utilisateur=None,
            anciennes_valeurs=kwargs.get('old_values', {}),
            nouvelles_valeurs={
                'serveur_smtp': instance.serveur_smtp,
                'port_smtp': instance.port_smtp,
                'utilisateur_smtp': instance.utilisateur_smtp,
                'mot_de_passe_smtp': instance.mot_de_passe_smtp,
                'email_expediteur': instance.email_expediteur,
                'nom_expediteur': instance.nom_expediteur,
                'utiliser_tls': instance.utiliser_tls,
            },
            commentaire='Mise à jour de la configuration email'
        )

@receiver(post_save, sender=ModeleEmail)
def journaliser_modele_email(sender, instance, created, **kwargs):
    """Enregistre les modifications des modèles d'email dans le journal"""
    if not created:
        JournalConfiguration.objects.create(
            type='modele_email',
            utilisateur=None,
            anciennes_valeurs=kwargs.get('old_values', {}),
            nouvelles_valeurs={
                'sujet': instance.sujet,
                'corps': instance.corps,
            },
            commentaire=f'Modification du modèle d\'email : {instance.get_type_display()}'
        )

@receiver(post_save, sender=ConfigurationSecurite)
def journaliser_configuration_securite(sender, instance, created, **kwargs):
    """Enregistre les modifications de la configuration de sécurité dans le journal"""
    if not created:
        JournalConfiguration.objects.create(
            type='securite',
            utilisateur=None,
            anciennes_valeurs=kwargs.get('old_values', {}),
            nouvelles_valeurs={
                'two_factor_authentication_active': instance.two_factor_authentication_active,
                'force_2fa_for_staff': instance.force_2fa_for_staff,
                'password_min_length': instance.password_min_length,
                'password_require_uppercase': instance.password_require_uppercase,
                'password_require_lowercase': instance.password_require_lowercase,
                'password_require_number': instance.password_require_number,
                'password_require_special_char': instance.password_require_special_char,
            },
            commentaire='Mise à jour de la configuration de sécurité'
        )

class Remboursement(models.Model):
    STATUT_CHOICES = (
        ('en_attente', 'En attente'),
        ('valide', 'Validé'),
        ('refuse', 'Refusé'),
        ('annule', 'Annulé'),
    )

    TYPE_CHOICES = (
        ('carte', 'Carte bancaire'),
        ('paypal', 'PayPal'),
        ('avoir', 'Avoir'),
    )

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='remboursements')
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    reference = models.CharField(max_length=100, unique=True)
    date_demande = models.DateTimeField(auto_now_add=True)
    date_traitement = models.DateTimeField(null=True, blank=True)
    traite_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='remboursements_traites')
    commentaire = models.TextField(blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = _('Remboursement')
        verbose_name_plural = _('Remboursements')
        ordering = ['-date_demande']

    def __str__(self):
        return f"Remboursement {self.reference} - {self.commande.numero}"

    def generer_reference(self):
        """Génère une référence unique pour le remboursement"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"REM-{timestamp}-{random_str}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = self.generer_reference()
        super().save(*args, **kwargs)

    def valider(self, traite_par=None):
        """Valide un remboursement"""
        if self.statut == 'en_attente':
            self.statut = 'valide'
            self.date_traitement = timezone.now()
            self.traite_par = traite_par
            self.save()
            return True
        return False

    def refuser(self, commentaire, traite_par=None):
        """Refuse un remboursement"""
        if self.statut == 'en_attente':
            self.statut = 'refuse'
            self.commentaire = commentaire
            self.date_traitement = timezone.now()
            self.traite_par = traite_par
            self.save()
            return True
        return False

    def annuler(self):
        """Annule un remboursement"""
        if self.statut == 'en_attente':
            self.statut = 'annule'
            self.date_traitement = timezone.now()
            self.save()
            return True
        return False

class Vente(models.Model):
    STATUT_CHOICES = (
        ('en_cours', 'En cours'),
        ('terminee', 'Terminée'),
        ('annulee', 'Annulée'),
    )

    MODE_PAIEMENT_CHOICES = (
        ('especes', 'Espèces'),
        ('carte', 'Carte bancaire'),
        ('mobile_money', 'Mobile Money'),
        ('cheque', 'Chèque'),
    )

    numero = models.CharField(max_length=50, unique=True)
    date_vente = models.DateTimeField(auto_now_add=True)
    vendeur = models.ForeignKey(User, on_delete=models.PROTECT, related_name='ventes')
    client = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='achats')
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_cours')
    mode_paiement = models.CharField(max_length=20, choices=MODE_PAIEMENT_CHOICES)
    montant_ht = models.DecimalField(max_digits=10, decimal_places=2)
    tva = models.DecimalField(max_digits=10, decimal_places=2)
    montant_ttc = models.DecimalField(max_digits=10, decimal_places=2)
    remise = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    commentaire = models.TextField(blank=True)
    reference_paiement = models.CharField(max_length=100, blank=True)
    ticket_imprime = models.BooleanField(default=False)

    class Meta:
        verbose_name = _('Vente')
        verbose_name_plural = _('Ventes')
        ordering = ['-date_vente']

    def __str__(self):
        return f"Vente {self.numero}"

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = f"V{timezone.now().strftime('%Y%m%d%H%M%S')}"
        super().save(*args, **kwargs)

    def calculer_totaux(self):
        """Calcule les totaux de la vente"""
        total_ht = sum(ligne.sous_total_ht for ligne in self.lignes.all())
        self.montant_ht = total_ht
        self.tva = total_ht * 0.20  # TVA à 20%
        self.montant_ttc = self.montant_ht + self.tva - self.remise
        self.save()

class VenteLigne(models.Model):
    vente = models.ForeignKey(Vente, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey(Produit, on_delete=models.PROTECT)
    quantite = models.PositiveIntegerField()
    prix_unitaire_ht = models.DecimalField(max_digits=10, decimal_places=2)
    tva = models.DecimalField(max_digits=10, decimal_places=2)
    remise = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    sous_total_ht = models.DecimalField(max_digits=10, decimal_places=2)
    sous_total_ttc = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = _('Ligne de vente')
        verbose_name_plural = _('Lignes de vente')

    def __str__(self):
        return f"{self.quantite} x {self.produit.nom}"

    def save(self, *args, **kwargs):
        self.sous_total_ht = self.quantite * self.prix_unitaire_ht
        self.sous_total_ttc = self.sous_total_ht * (1 + self.tva / 100) - self.remise
        super().save(*args, **kwargs)
        self.vente.calculer_totaux()

class Ticket(models.Model):
    STATUT_CHOICES = (
        ('ouvert', 'Ouvert'),
        ('en_cours', 'En cours'),
        ('resolu', 'Résolu'),
        ('ferme', 'Fermé'),
    )

    PRIORITE_CHOICES = (
        ('basse', 'Basse'),
        ('normale', 'Normale'),
        ('haute', 'Haute'),
        ('urgente', 'Urgente'),
    )

    numero = models.CharField(max_length=50, unique=True)
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tickets')
    sujet = models.CharField(max_length=200)
    description = models.TextField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='ouvert')
    priorite = models.CharField(max_length=20, choices=PRIORITE_CHOICES, default='normale')
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    date_resolution = models.DateTimeField(null=True, blank=True)
    assigne_a = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='tickets_assignes')
    categorie = models.CharField(max_length=100, blank=True)
    commande = models.ForeignKey(Commande, on_delete=models.SET_NULL, null=True, blank=True, related_name='tickets')

    class Meta:
        verbose_name = _('Ticket')
        verbose_name_plural = _('Tickets')
        ordering = ['-date_creation']

    def __str__(self):
        return f"Ticket #{self.numero} - {self.sujet}"

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = f"TKT-{timezone.now().strftime('%Y%m%d%H%M%S')}"
        super().save(*args, **kwargs)

class MessageTicket(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='messages')
    expediteur = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    date_envoi = models.DateTimeField(auto_now_add=True)
    est_interne = models.BooleanField(default=False)
    pieces_jointes = models.FileField(upload_to='tickets/pieces_jointes/', null=True, blank=True)

    class Meta:
        verbose_name = _('Message de ticket')
        verbose_name_plural = _('Messages de tickets')
        ordering = ['date_envoi']

    def __str__(self):
        return f"Message de {self.expediteur.username} pour le ticket #{self.ticket.numero}"

class Taxe(models.Model):
    nom = models.CharField(max_length=100)
    taux = models.DecimalField(max_digits=5, decimal_places=2)  # Pourcentage
    description = models.TextField(blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    pays = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=100, blank=True)
    code = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name = _('Taxe')
        verbose_name_plural = _('Taxes')
        ordering = ['nom']

    def __str__(self):
        return f"{self.nom} ({self.taux}%)"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = f"TAX-{timezone.now().strftime('%Y%m%d%H%M%S')}"
        super().save(*args, **kwargs)

class ReponseAvis(models.Model):
    avis = models.ForeignKey(Avis, on_delete=models.CASCADE, related_name='reponses')
    auteur = models.ForeignKey(User, on_delete=models.CASCADE)
    contenu = models.TextField()
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    est_modere = models.BooleanField(default=False)
    modere_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reponses_moderees')
    date_moderation = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _('Réponse à un avis')
        verbose_name_plural = _('Réponses aux avis')
        ordering = ['date_creation']

    def __str__(self):
        return f"Réponse de {self.auteur.username} à l'avis #{self.avis.id}"

    def moderer(self, moderateur):
        """Modère la réponse"""
        self.est_modere = True
        self.modere_par = moderateur
        self.date_moderation = timezone.now()
        self.save()

def login_redirect(request):
    if request.user.role == 'admin':
        return redirect('admin_dashboard')
    elif request.user.role == 'vendeur':
        return redirect('vendeur_dashboard')
    else:
        return redirect('mon_compte')

class HistoriqueCommande(models.Model):
    """
    Modèle pour tracer l'historique des modifications d'une commande.
    """
    ACTION_CHOICES = (
        ('creation', 'Création'),
        ('modification', 'Modification'),
        ('changement_statut', 'Changement de statut'),
        ('paiement', 'Paiement'),
        ('annulation', 'Annulation'),
    )

    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='historique')
    utilisateur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    details = models.JSONField(default=dict)
    date = models.DateTimeField(auto_now_add=True)
    commentaire = models.TextField(blank=True)

    class Meta:
        verbose_name = _('Historique de commande')
        verbose_name_plural = _('Historique des commandes')
        ordering = ['-date']

    def __str__(self):
        return f"{self.get_action_display()} - {self.commande.numero} ({self.date})"

class Client(models.Model):
    TYPE_CHOICES = [('particulier', 'Particulier'), ('entreprise', 'Entreprise')]
    STATUT_CHOICES = [('actif', 'Actif'), ('inactif', 'Inactif')]
    FIDELITE_CHOICES = [('nouveau', 'Nouveau'), ('regulier', 'Régulier'), ('fidele', 'Fidèle')]

    nom = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    telephone = models.CharField(max_length=20)
    type_client = models.CharField(max_length=20, choices=TYPE_CHOICES)
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='actif')
    fidelite = models.CharField(max_length=10, choices=FIDELITE_CHOICES, default='nouveau')
    adresse = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_creation']
        verbose_name = 'Client'
        verbose_name_plural = 'Clients'

    def __str__(self):
        return self.nom

    def get_total_achats(self):
        """Retourne le montant total des achats du client"""
        return self.commande_set.aggregate(total=models.Sum('montant_total'))['total'] or 0

    def get_nombre_commandes(self):
        """Retourne le nombre total de commandes du client"""
        return self.commande_set.count()

    def get_derniere_commande(self):
        """Retourne la date de la dernière commande"""
        derniere_commande = self.commande_set.order_by('-date_commande').first()
        return derniere_commande.date_commande if derniere_commande else None

class PaiementConfiguration(models.Model):
    stripe_active = models.BooleanField(default=False, verbose_name="Activer Stripe")
    stripe_public_key = models.CharField(max_length=255, blank=True, null=True, verbose_name="Clé Publique Stripe")
    stripe_secret_key = models.CharField(max_length=255, blank=True, null=True, verbose_name="Clé Secrète Stripe")
    
    paypal_active = models.BooleanField(default=False, verbose_name="Activer PayPal")
    paypal_client_id = models.CharField(max_length=255, blank=True, null=True, verbose_name="Client ID PayPal")
    paypal_client_secret = models.CharField(max_length=255, blank=True, null=True, verbose_name="Secret Client PayPal")

    paiement_livraison_active = models.BooleanField(default=True, verbose_name="Activer Paiement à la livraison")

    # Nouveaux moyens de paiement
    mobile_money_active = models.BooleanField(default=False, verbose_name="Activer Mobile Money")
    mobile_money_info = models.TextField(blank=True, null=True, verbose_name="Informations pour Mobile Money", help_text="Affichez les instructions pour le paiement par Mobile Money (ex: numéros à contacter).")

    virement_bancaire_active = models.BooleanField(default=False, verbose_name="Activer Virement Bancaire")
    virement_bancaire_info = models.TextField(blank=True, null=True, verbose_name="Informations pour Virement Bancaire", help_text="Affichez les détails du compte bancaire (IBAN, BIC, nom de la banque).")

    def __str__(self):
        return "Configuration des Paiements"

    class Meta:
        verbose_name = "Configuration des Paiements"
        verbose_name_plural = "Configuration des Paiements"

    def save(self, *args, **kwargs):
        self.pk = 1
        super(PaiementConfiguration, self).save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

class ConfigurationLivraison(models.Model):
    livraison_standard_active = models.BooleanField(default=True, verbose_name="Activer la livraison standard")
    cout_livraison_standard = models.DecimalField(max_digits=10, decimal_places=2, default=5000, verbose_name="Coût de la livraison standard")
    
    livraison_gratuite_active = models.BooleanField(default=False, verbose_name="Activer la livraison gratuite")
    seuil_livraison_gratuite = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name="Seuil pour livraison gratuite", help_text="Montant minimum de commande pour bénéficier de la livraison gratuite.")

    livraison_express_active = models.BooleanField(default=False, verbose_name="Activer la livraison express")
    cout_livraison_express = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name="Coût de la livraison express")

    def __str__(self):
        return "Configuration de la Livraison"

    class Meta:
        verbose_name = "Configuration de la Livraison"
        verbose_name_plural = "Configurations de Livraison"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

from django.contrib import admin
from django.contrib.auth.models import User
from .models import (
    Produit,
    Commande,
    Paiement,
    Notification,
    AuditLog,
    VarianteProduit
)

@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ('nom', 'actif')
    list_filter = ('actif',)
    search_fields = ('nom', 'description')

@admin.register(VarianteProduit)
class VarianteProduitAdmin(admin.ModelAdmin):
    list_display = ('produit', 'nom', 'valeur', 'prix_supplement', 'stock', 'actif')
    list_filter = ('nom', 'actif', 'produit')
    search_fields = ('produit__nom', 'valeur', 'code_sku')
    list_editable = ('stock', 'actif')
    readonly_fields = ('code_sku', 'date_creation', 'date_modification')
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('produit', 'nom', 'valeur', 'code_sku')
        }),
        ('Prix et stock', {
            'fields': ('prix_supplement', 'stock', 'stock_minimum')
        }),
        ('Statut', {
            'fields': ('actif',)
        }),
        ('Dates', {
            'fields': ('date_creation', 'date_modification'),
            'classes': ('collapse',)
        }),
    )

@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ('numero', 'client', 'date_commande', 'statut', 'montant_total')
    list_filter = ('statut', 'date_commande')
    search_fields = ('numero', 'client__email')

@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ('reference', 'commande', 'methode', 'montant', 'statut', 'date_creation')
    list_filter = ('methode', 'statut', 'date_creation')
    search_fields = ('reference', 'commande__numero')

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('email', 'first_name', 'last_name', 'is_staff', 'is_active')
    list_filter = ('is_staff', 'is_active')
    search_fields = ('email', 'first_name', 'last_name')

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'titre', 'lu', 'date_creation')
    list_filter = ('lu', 'date_creation')
    search_fields = ('titre', 'message')

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'action', 'date', 'ip_address')
    list_filter = ('action', 'date')
    search_fields = ('utilisateur__email', 'details')

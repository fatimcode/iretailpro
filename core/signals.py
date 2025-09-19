from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import Commande, Produit, Notification, Stock
from django.contrib.auth.models import User

@receiver(post_save, sender=Commande)
def creer_notification_commande(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            utilisateur=instance.utilisateur,
            titre="Nouvelle commande",
            message=f"Votre commande #{instance.numero} a été créée avec succès.",
            lien=f"/commande/{instance.id}/"
        )

@receiver(post_save, sender=Produit)
def verifier_stock_produit(sender, instance, **kwargs):
    if instance.stock <= instance.seuil_alerte:
        Notification.objects.create(
            utilisateur=instance.vendeur,
            titre="Alerte stock",
            message=f"Le stock du produit {instance.nom} est bas ({instance.stock} unités restantes).",
            lien=f"/produit/{instance.id}/"
        )

@receiver(post_delete, sender=Produit)
def notifier_suppression_produit(sender, instance, **kwargs):
    Notification.objects.create(
        utilisateur=instance.vendeur,
        titre="Produit supprimé",
        message=f"Le produit {instance.nom} a été supprimé.",
        lien="/produits/"
    )

@receiver(post_save, sender=Commande)
def mettre_a_jour_stock(sender, instance, created, **kwargs):
    if created and instance.statut in ['en_preparation', 'en_livraison']:
        for ligne in instance.lignes.all():
            produit = ligne.produit
            if produit.stock_actuel >= ligne.quantite:
                produit.stock_actuel -= ligne.quantite
                produit.save()
                
                # Créer un mouvement de stock
                MouvementStock.objects.create(
                    produit=produit,
                    type='sortie',
                    quantite=ligne.quantite,
                    utilisateur=instance.client,
                    commentaire=f"Sortie pour commande {instance.numero}"
                )

@receiver(post_save, sender=Produit)
def creer_stock_info(sender, instance, created, **kwargs):
    if created:
        Stock.objects.create(
            produit=instance,
            quantite=instance.stock_actuel,
            seuil_alerte=instance.stock_minimum
        )

@receiver(post_save, sender=Commande)
def notifier_nouvelle_commande(sender, instance, created, **kwargs):
    if created:
        # Notifier les administrateurs
        for admin in User.objects.filter(is_staff=True):
            Notification.objects.create(
                utilisateur=admin,
                type='commande',
                titre='Nouvelle commande',
                message=f"Une nouvelle commande a été passée par {instance.client.username}",
                lien=f"/admin/core/commande/{instance.id}/change/"
            ) 
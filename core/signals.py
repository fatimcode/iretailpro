from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import Commande, Produit, Notification, Stock, User


@receiver(post_save, sender=Commande)
def notifier_creation_commande(sender, instance, created, **kwargs):
    if not created:
        return
    try:
        # Notifier les administrateurs (notre Commande a un Client, pas un User)
        client_nom = getattr(instance.client, 'nom', 'Client')
        for admin in User.objects.filter(is_staff=True):
            Notification.objects.create(
                utilisateur=admin,
                type='commande',
                titre='Nouvelle commande',
                message=f"Nouvelle commande #{instance.numero} par {client_nom}",
                lien=f"/commande/{instance.id}/"
            )
    except Exception:
        pass


@receiver(post_save, sender=Produit)
def alerte_stock_produit(sender, instance, **kwargs):
    try:
        seuil = 10
        if instance.stock_actuel <= seuil:
            for admin in User.objects.filter(is_staff=True):
                Notification.objects.create(
                    utilisateur=admin,
                    type='stock',
                    titre='Alerte stock',
                    message=f"Stock bas pour {instance.nom} ({instance.stock_actuel})",
                    lien=f"/produits/{instance.id}/edit/"
                )
    except Exception:
        pass


@receiver(post_delete, sender=Produit)
def notifier_suppression_produit(sender, instance, **kwargs):
    try:
        for admin in User.objects.filter(is_staff=True):
            Notification.objects.create(
                utilisateur=admin,
                type='stock',
                titre='Produit supprimé',
                message=f"Le produit {instance.nom} a été supprimé.",
                lien="/products/"
            )
    except Exception:
        pass


@receiver(post_save, sender=Produit)
def creer_ou_maj_stock_info(sender, instance, created, **kwargs):
    try:
        # Créer/mettre à jour l'entrée Stock liée au produit (optionnel, seuil par défaut 10)
        stock_obj, _ = Stock.objects.get_or_create(produit=instance, defaults={
            'quantite': instance.stock_actuel,
            'seuil_alerte': 10,
        })
        if not created:
            stock_obj.quantite = instance.stock_actuel
            stock_obj.save(update_fields=['quantite', 'date_derniere_mise_a_jour'])
    except Exception:
        pass
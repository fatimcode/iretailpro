from django.urls import path, include
from django.views.generic import RedirectView
from . import views
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect

app_name = 'core'

urlpatterns = [
    # URLs publiques et client
    path('', views.accueil, name='home'),  # Page d'accueil principale
    path('accueil/', views.accueil, name='accueil'),
    path('catalogue/', views.liste_produits, name='catalogue'),
    path('catalog/', views.liste_produits, name='catalog'),  # Alias pour le catalogue
    
    # URLs pour le template Karl-Master
    path('karl/', views.karl_index, name='karl_index'),
    # Vue boutique accessible directement sous /karl/boutique/
    path('karl/boutique/', views.karl_shop, name='karl_shop'),
    # Rediriger /boutique/ vers /karl/boutique/ en conservant les paramètres
    path('boutique/', RedirectView.as_view(pattern_name='core:karl_shop', query_string=True), name='boutique_redirect'),
    path('produit/<int:product_id>/', views.karl_product_details, name='karl_product_details'),
    path('checkout/', views.karl_checkout, name='karl_checkout'),
    path('checkout/payment/', views.karl_checkout_payment, name='karl_checkout_payment'),
    path('checkout/confirm/', views.karl_checkout_confirm, name='karl_checkout_confirm'),
    path('karl/produit/<int:product_id>/', views.karl_product_details, name='karl_product_details'),
    
    # URLs panier (compatibilité: 'panier' et alias 'karl_cart')
    path('panier/', views.karl_cart, name='panier'),
    path('karl/panier/', views.karl_cart, name='karl_cart'),
    path('add-to-cart/', views.add_to_cart, name='add_to_cart'),
    path('update-cart-quantity/', views.update_cart_quantity, name='update_cart_quantity'),
    path('remove-from-cart/', views.remove_from_cart, name='remove_from_cart'),
    path('get-cart-count/', views.get_cart_count, name='get_cart_count'),
    
    # Gestion des produits et catégories
    path('produits/categories/', views.organiser_categories, name='organiser_categories'),
    path('produits/variantes/', views.gerer_variantes, name='gerer_variantes'),
    path('variantes/', views.gerer_variantes, name='variantes_liste'),
    path('variantes/ajouter/', views.variante_add, name='variante_add'),
    path('variantes/<int:pk>/', views.variante_detail, name='variante_detail'),
    path('variantes/<int:pk>/modifier/', views.variante_edit, name='variante_edit'),
    path('variantes/<int:pk>/supprimer/', views.variante_delete, name='variante_delete'),
    path('produits/<int:produit_id>/variantes/', views.variantes_produit, name='variantes_produit'),
    path('produit/<slug:slug>/', views.detail_produit, name='detail_produit'),
    path('categories/', views.categories_list, name='categories_list'),
    path('categories/ajouter/', views.categorie_add, name='categorie_add'),
    path('categories/<int:pk>/modifier/', views.categorie_edit, name='categorie_edit'),
    path('categories/<int:pk>/supprimer/', views.categorie_delete, name='categorie_delete'),
    
    # Reste des URLs... (désactivation des anciennes routes panier pour éviter les conflits)
    # Anciennes routes remplacées par karl_cart
    # path('panier/', views.voir_panier, name='panier'),
    # path('cart/', views.voir_panier, name='cart'),  # Alias pour le panier
    path('panier/ajouter/<int:produit_id>/', views.ajouter_au_panier, name='ajouter_au_panier'),
    path('checkout-old/', views.creer_checkout, name='checkout_old'),
    path('mes-commandes/', views.mes_commandes, name='mes_commandes'),
    path('commande/<str:numero>/', views.detail_commande, name='detail_commande'),
    
    # URLs d'authentification
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register, name='register'),
    path('client-login/', views.client_login_view, name='client_login'),
    path('admin-login/', views.admin_login_view, name='admin_login'),
    
    # Promotions
    path('promotions/', views.promotions_list, name='promotions_list'),
    path('promotions/create/', views.promotion_create, name='promotion_create'),
    path('promotions/<int:promotion_id>/edit/', views.promotion_edit, name='promotion_edit'),
    path('promotions/<int:promotion_id>/delete/', views.promotion_delete, name='promotion_delete'),
    path('promotions/<int:promotion_id>/toggle/', views.promotion_toggle_status, name='promotion_toggle_status'),
    
    # Notifications
    path('notifications/', views.notifications_list, name='notifications_list'),
    path('notifications/<int:notification_id>/read/', views.notification_mark_read, name='notification_mark_read'),
    path('notifications/<int:notification_id>/delete/', views.notification_delete, name='notification_delete'),
    path('notifications/create-system/', views.create_system_notification, name='create_system_notification'),
    
    # Rapports
    path('rapports/', views.rapports_ventes, name='rapports'),
    path('rapports/export-excel/', views.export_rapport_excel, name='export_rapport_excel'),
    path('rapports/export-pdf/', views.export_rapport_pdf, name='export_rapport_pdf'),
    
    # Gestion des produits e-commerce
    path('produits-management/', views.produits_management, name='produits_management'),
    path('produits/add/', views.produit_add, name='produit_add'),
    path('produits/<int:pk>/', views.produit_detail, name='produit_detail'),
    path('produits/<int:pk>/edit/', views.produit_edit, name='produit_edit'),
    path('produits/<int:pk>/delete/', views.produit_delete, name='produit_delete'),
    path('produits/<int:pk>/toggle/', views.produit_toggle_status, name='produit_toggle_status'),
    path('sync-ecommerce/', views.sync_ecommerce, name='sync_ecommerce'),

    # Dashboard principal (correspond à index.html dans le template)
    path('dashboard/', views.dashboard, name='dashboard'),
    path('index/', views.dashboard, name='index'),  # Alias pour index.html
    
    # Widgets (correspond à pages/widgets.html)
    path('widgets/', views.widgets, name='widgets'),
    
    # Charts (correspond aux pages charts du template)
    path('charts/morris/', views.charts_morris, name='charts_morris'),
    path('charts/flot/', views.charts_flot, name='charts_flot'),
    path('charts/inline/', views.charts_inline, name='charts_inline'),
    
    # UI Elements (correspond aux pages UI du template)
    path('ui/general/', views.ui_general, name='ui_general'),
    path('ui/icons/', views.ui_icons, name='ui_icons'),
    path('ui/buttons/', views.ui_buttons, name='ui_buttons'),
    path('ui/sliders/', views.ui_sliders, name='ui_sliders'),
    path('ui/timeline/', views.ui_timeline, name='ui_timeline'),
    
    # Forms (correspond aux pages forms du template)
    path('forms/general/', views.forms_general, name='forms_general'),
    path('forms/advanced/', views.forms_advanced, name='forms_advanced'),
    path('forms/editors/', views.forms_editors, name='forms_editors'),
    
    # Tables (correspond aux pages tables du template)
    path('tables/simple/', views.tables_simple, name='tables_simple'),
    path('tables/data/', views.tables_data, name='tables_data'),
    
    # Calendar (correspond à pages/calendar.html)
    path('calendar/', views.calendar, name='calendar'),
    
    # Mailbox (correspond à pages/mailbox.html)
    path('mailbox/', views.mailbox, name='mailbox'),
    
    # Examples (correspond aux pages examples du template)
    path('examples/invoice/', views.examples_invoice, name='examples_invoice'),
    path('examples/login/', views.examples_login, name='examples_login'),
    path('examples/register/', views.examples_register, name='examples_register'),
    path('examples/lockscreen/', views.examples_lockscreen, name='examples_lockscreen'),
    path('examples/404/', views.examples_404, name='examples_404'),
    path('examples/500/', views.examples_500, name='examples_500'),
    path('examples/blank/', views.examples_blank, name='examples_blank'),
    
    # Produits
    path('products/', views.products_management, name='products_management'),
    path('produits/<slug:slug>/', views.detail_produit, name='produit_detail'),
    
    # Stocks
    path('stocks/', views.liste_stock, name='stocks'),
    path('stocks/alertes/', views.stock_alertes, name='stock_alertes'),
    
    # Ventes
    path('sales/', views.sales_pos, name='sales_pos'),
    path('sales/new/', views.sale_new, name='sale_new'),
    path('sales/<int:pk>/', views.sale_detail, name='sale_detail'),
    path('sales/history/', views.sales_history, name='sales_history'),
    path('gestion-ventes/', views.gestion_ventes, name='gestion_ventes'),
    
    # E-commerce
    path('ecommerce/orders/', views.ecommerce_orders, name='ecommerce_orders'),
    path('ecommerce/orders/<int:pk>/', views.order_detail, name='order_detail'),
    path('ecommerce/orders/<int:pk>/cancel/', views.order_cancel, name='order_cancel'),
    path('ecommerce/customers/', views.ecommerce_customers, name='ecommerce_customers'),
    
    # Clients
    path('clients/', views.clients_list, name='clients_list'),
    path('clients/add/', views.client_add, name='client_add'),
    path('clients/<int:pk>/', views.client_detail, name='client_detail'),
    path('clients/<int:pk>/edit/', views.client_edit, name='client_edit'),
    path('clients/<int:pk>/delete/', views.client_delete, name='client_delete'),
    path('clients/<int:pk>/statut/', views.client_toggle_status, name='client_toggle_status'),
    path('clients/<int:pk>/commandes/', views.client_commandes, name='client_commandes'),
    
    # Utilisateurs
    path('users/', views.users_list, name='users_list'),
    path('users/add/', views.user_add, name='user_add'),
    path('users/<int:pk>/', views.user_detail, name='user_detail'),
    path('users/<int:pk>/edit/', views.user_edit, name='user_edit'),
    
    # Notifications
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/sms/', views.notifications_sms, name='notifications_sms'),
    path('notifications/email/', views.notifications_email, name='notifications_email'),
    path('notifications/mark-read/', views.notification_mark_read, name='notification_mark_read'),
    
    # Retours
    path('returns/', views.returns, name='returns'),
    path('returns/new/', views.return_new, name='return_new'),
    path('returns/<int:pk>/', views.return_detail, name='return_detail'),

    # URLs des commandes
    path('commandes/', views.commandes_list, name='commandes_list'),
    path('commandes/ajouter/', views.commande_add, name='commande_add'),
    path('commandes/<int:pk>/', views.commande_detail, name='commande_detail'),
    path('commandes/<int:pk>/modifier/', views.commande_edit, name='commande_edit'),
    path('commandes/<int:pk>/supprimer/', views.commande_delete, name='commande_delete'),
    path('commandes/<int:pk>/statut/', views.commande_update_status, name='commande_update_status'),
    
    # URLs des rapports
    path('rapports/', views.rapports, name='rapports'),
    
    # URLs des API
    path('api/produit/<int:pk>/', views.api_produit, name='api_produit'),
    
    # Receipts
    path('receipts/<str:format>/<int:pk>/', views.generate_receipt, name='generate_receipt'),

    path('gestion-produits/', views.gestion_produits, name='gestion_produits'),
    path('gestion-utilisateurs/', views.gestion_utilisateurs, name='gestion_utilisateurs'),

    # Gestion
    path('gestion-ventes/', views.gestion_ventes, name='gestion_ventes'),

    path('admin/configuration/', views.admin_configuration, name='admin_configuration'),

    path('qrcodes/generer/', views.qr_generate, name='qr_generate'),
    path('qrcodes/scanner/', views.qr_scan, name='qr_scan'),
] 
def karl_shop(request):
    """Vue pour la page boutique du template Karl-Master"""
    produits = Produit.objects.filter(actif=True)
    categories = Categorie.objects.all()
    
    # Filtrage par catégorie et sous-catégorie
    category_filter = request.GET.get('category')
    subcategory_filter = request.GET.get('subcategory')
    
    # Si des produits existent en base, les utiliser
    if produits.exists():
        context = {
            'produits': produits,
            'categories': categories,
            'category_filter': category_filter,
            'subcategory_filter': subcategory_filter,
            'total_produits': produits.count(),
        }
        return render(request, 'karl-master/shop-pro-enhanced.html', context)
    
    # Si aucun produit en base, créer des données de démo avec images existantes
    if not produits:
        class ProduitDemo:
            def __init__(self, id, nom, description, prix, image_name, categorie_nom, category='homme', product_type='vetements'):
                self.id = id
                self.nom = nom
                self.description = description
                self.prix = prix
                self.image_name = image_name
                # Créer une classe Categorie dynamique sans conflit avec type()
                CategorieClass = type('Categorie', (), {'nom': categorie_nom, 'id': id})
                self.categorie = CategorieClass()
                self.category = category
                self.type = product_type
        
        produits_demo = [
            # Homme
            ProduitDemo(1, 'Chemise Homme Premium', 'Chemise élégante en coton premium', 79.90, 'product-1.jpg', 'Mode Homme', 'homme', 'vetements'),
            ProduitDemo(2, 'Costume Homme Classique', 'Costume 2 pièces élégant', 299.90, 'product-2.jpg', 'Mode Homme', 'homme', 'vetements'),
            ProduitDemo(3, 'Polo Homme Sport', 'Polo respirant et moderne', 59.90, 'product-3.jpg', 'Mode Homme', 'homme', 'vetements'),
            ProduitDemo(4, 'Chaussures Homme Cuir', 'Chaussures en cuir véritable', 149.90, 'product-4.jpg', 'Chaussures Homme', 'homme', 'chaussures'),
            ProduitDemo(5, 'Baskets Homme Sport', 'Baskets confortables et stylées', 129.90, 'product-5.jpg', 'Chaussures Homme', 'homme', 'chaussures'),
            ProduitDemo(6, 'Montre Homme Élégante', 'Montre avec bracelet cuir', 199.90, 'product-6.jpg', 'Accessoires Homme', 'homme', 'accessoires'),
            
            # Femme
            ProduitDemo(7, 'Robe Femme Élégante', 'Robe de soirée moderne', 129.90, 'product-7.jpg', 'Mode Femme', 'femme', 'vetements'),
            ProduitDemo(8, 'Blouse Femme Chic', 'Blouse en soie naturelle', 89.90, 'product-8.jpg', 'Mode Femme', 'femme', 'vetements'),
            ProduitDemo(9, 'Jupe Femme Tendance', 'Jupe moderne et confortable', 69.90, 'product-9.jpg', 'Mode Femme', 'femme', 'vetements'),
            ProduitDemo(10, 'Escarpins Femme', 'Escarpins confortables et élégants', 119.90, 'product-10.jpg', 'Chaussures Femme', 'femme', 'chaussures'),
            ProduitDemo(11, 'Sandales Femme', 'Sandales d\'été élégantes', 79.90, 'product-11.jpg', 'Chaussures Femme', 'femme', 'chaussures'),
            ProduitDemo(12, 'Sac à Main Cuir', 'Sac à main en cuir premium', 179.90, 'product-12.jpg', 'Accessoires Femme', 'femme', 'accessoires'),
        ]
        
        # Filtrer les produits selon les critères
        if category_filter or subcategory_filter:
            produits_filtres = []
            for produit in produits_demo:
                if category_filter and produit.category != category_filter:
                    continue
                if subcategory_filter and produit.type != subcategory_filter:
                    continue
                produits_filtres.append(produit)
            produits = produits_filtres
        else:
            produits = produits_demo
        
        context = {
            'produits': produits,
            'categories': categories,
            'category_filter': category_filter,
            'subcategory_filter': subcategory_filter,
            'total_produits': len(produits),
        }
    
    return render(request, 'karl-master/shop-pro-enhanced.html', context)

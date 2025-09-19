# 🛒 iRetailPro - Solution SaaS de Commerce Électronique

[![Django](https://img.shields.io/badge/Django-5.2-green.svg)](https://www.djangoproject.com/)
[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![Stripe](https://img.shields.io/badge/Stripe-API-orange.svg)](https://stripe.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**iRetailPro** est une solution SaaS complète de commerce électronique développée en Django, conçue pour les entreprises souhaitant digitaliser leur activité commerciale avec des fonctionnalités avancées de gestion.

## 🌟 Fonctionnalités principales

### 🛍️ **E-commerce**
- **Catalogue de produits** avec filtres avancés et recherche
- **Panier d'achat** avec gestion des sessions
- **Processus de commande** complet et sécurisé
- **Intégration Stripe** pour les paiements en ligne
- **Gestion des factures** avec génération PDF automatique
- **Système de codes promo** et réductions

### 📊 **Gestion commerciale**
- **Point de vente (POS)** en temps réel
- **Gestion des stocks** avec alertes automatiques
- **Mouvements de stock** tracés et historisés
- **Gestion des commandes** avec statuts multiples
- **Système de notifications** en temps réel

### 👥 **Gestion des utilisateurs**
- **Rôles multiples** : Admin, Vendeur, Client
- **Authentification à deux facteurs (2FA)**
- **Profils utilisateurs** personnalisés
- **Gestion des adresses** de livraison
- **Historique des commandes** détaillé

### 📈 **Analytics & Rapports**
- **Tableaux de bord** avec statistiques en temps réel
- **Rapports de ventes** détaillés
- **Export PDF/Excel** des données
- **Graphiques de performance** interactifs
- **Métriques de conversion** et rétention

### 🔍 **Fonctionnalités avancées**
- **QR codes** pour les produits
- **Scanner QR** intégré
- **Système de fidélité** avec points
- **Gestion des retours** et remboursements
- **Configuration flexible** de l'application

## 🚀 Installation

### Prérequis
- Python 3.8 ou supérieur
- pip (gestionnaire de paquets Python)
- Git

### 1. Cloner le repository
```bash
git clone https://github.com/votre-username/iretailpro.git
cd iretailpro
```

### 2. Créer un environnement virtuel
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 3. Installer les dépendances
```bash
pip install -r requirements.txt
```

### 4. Configuration de l'environnement
Créer un fichier `.env` à la racine du projet :
```env
# Configuration Django
SECRET_KEY=votre-clé-secrète-django
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Configuration Stripe
STRIPE_PUBLIC_KEY=pk_test_votre-clé-publique-stripe
STRIPE_SECRET_KEY=sk_test_votre-clé-secrète-stripe
STRIPE_WEBHOOK_SECRET=whsec_votre-webhook-secret

# Configuration Email
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=votre-email@gmail.com
EMAIL_HOST_PASSWORD=votre-mot-de-passe-app

# Configuration Base de données
DATABASE_URL=sqlite:///db.sqlite3
```

### 5. Migrations et base de données
```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Créer un superutilisateur
```bash
python manage.py createsuperuser
```

### 7. Collecter les fichiers statiques
```bash
python manage.py collectstatic
```

### 8. Lancer le serveur de développement
```bash
python manage.py runserver
```

L'application sera accessible à l'adresse : http://127.0.0.1:8000

## 📁 Structure du projet

```
iretailpro/
├── boutique_saas/          # Configuration principale Django
│   ├── settings.py         # Paramètres de l'application
│   ├── urls.py            # URLs principales
│   └── wsgi.py            # Configuration WSGI
├── core/                   # Application principale
│   ├── models.py          # Modèles de données
│   ├── views.py           # Vues et logique métier
│   ├── forms.py           # Formulaires
│   ├── urls.py            # URLs de l'application
│   ├── admin.py           # Interface d'administration
│   ├── signals.py         # Signaux Django
│   └── templates/         # Templates HTML
├── media/                  # Fichiers uploadés
├── static/                 # Fichiers statiques
├── requirements.txt        # Dépendances Python
├── manage.py              # Script de gestion Django
└── README.md              # Ce fichier
```

## 🔧 Configuration

### Configuration Stripe
1. Créez un compte sur [Stripe](https://stripe.com/)
2. Récupérez vos clés API dans le dashboard
3. Configurez les webhooks pour les événements de paiement

### Configuration Email
1. Configurez un serveur SMTP (Gmail, SendGrid, etc.)
2. Activez l'authentification à deux facteurs si nécessaire
3. Testez l'envoi d'emails

### Configuration de la base de données
L'application utilise SQLite par défaut. Pour la production, configurez PostgreSQL ou MySQL.

## 👥 Rôles utilisateurs

### 🏢 **Administrateur**
- Accès complet à toutes les fonctionnalités
- Gestion des utilisateurs et rôles
- Configuration de l'application
- Rapports et analytics avancés

### 👨‍💼 **Vendeur**
- Gestion des produits et stocks
- Point de vente (POS)
- Gestion des commandes
- Rapports de vente

### 👤 **Client**
- Navigation dans le catalogue
- Gestion du panier d'achat
- Historique des commandes
- Gestion du profil

## 🛠️ API Endpoints

### Authentification
- `POST /login/` - Connexion utilisateur
- `POST /register/` - Inscription
- `POST /logout/` - Déconnexion

### Produits
- `GET /catalogue/` - Liste des produits
- `GET /produit/<slug>/` - Détail d'un produit
- `POST /produits/ajouter/` - Ajouter un produit (admin/vendeur)

### Commandes
- `GET /commandes/` - Liste des commandes
- `POST /commandes/ajouter/` - Créer une commande
- `GET /commande/<id>/` - Détail d'une commande

### Panier
- `POST /panier/update/<id>/` - Mettre à jour le panier
- `POST /panier/remove/<id>/` - Supprimer du panier
- `GET /panier/` - Afficher le panier

## 🔒 Sécurité

### Authentification à deux facteurs (2FA)
- Génération de QR codes pour les applications d'authentification
- Validation des codes TOTP
- Activation/désactivation par l'utilisateur

### Gestion des tentatives de connexion
- Limitation à 5 tentatives échouées
- Verrouillage temporaire du compte (30 minutes)
- Journalisation des tentatives

### Journalisation des actions
- Toutes les actions importantes sont journalisées
- Traçabilité complète des modifications
- Conformité RGPD

## 📊 Fonctionnalités avancées

### QR Codes
- Génération automatique de QR codes pour les produits
- Scanner QR intégré pour la gestion des stocks
- Historique des scans

### Système de fidélité
- Points de fidélité automatiques
- Récompenses et avantages
- Cartes de fidélité virtuelles

### Notifications
- Notifications en temps réel
- Emails automatiques
- Alertes de stock bas

## 🚀 Déploiement

### Production avec Docker
```bash
# Construire l'image
docker build -t iretailpro .

# Lancer le conteneur
docker run -p 8000:8000 iretailpro
```

### Déploiement sur serveur
1. Configurez un serveur web (Nginx, Apache)
2. Utilisez Gunicorn comme serveur WSGI
3. Configurez une base de données PostgreSQL
4. Activez HTTPS avec Let's Encrypt

## 🤝 Contribution

1. Fork le projet
2. Créez une branche pour votre fonctionnalité (`git checkout -b feature/AmazingFeature`)
3. Committez vos changements (`git commit -m 'Add some AmazingFeature'`)
4. Push vers la branche (`git push origin feature/AmazingFeature`)
5. Ouvrez une Pull Request

## 📝 Licence

Ce projet est sous licence MIT. Voir le fichier `LICENSE` pour plus de détails.

## 📞 Support

- **Email** : support@iretailpro.com
- **Documentation** : [docs.iretailpro.com](https://docs.iretailpro.com)
- **Issues** : [GitHub Issues](https://github.com/votre-username/iretailpro/issues)

## 🙏 Remerciements

- [Django](https://www.djangoproject.com/) - Framework web
- [Stripe](https://stripe.com/) - Paiements en ligne
- [Bootstrap](https://getbootstrap.com/) - Framework CSS
- [Chart.js](https://www.chartjs.org/) - Graphiques
- [QR Code](https://pypi.org/project/qrcode/) - Génération de QR codes

---

**Développé avec ❤️ par l'équipe iRetailPro** 
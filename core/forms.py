from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.validators import RegexValidator
from .models import (
    User, Categorie, Produit, Commande, Paiement, Plan, Abonnement,
    Facture, ProgrammeFidelite, CarteFidelite, Recompense, Retour,
    ConfigurationGenerale, ConfigurationPaiement, ConfigurationEmail,
    ModeleEmail, ConfigurationSecurite, AdresseLivraison, Client,
    CommandeItem, MouvementStock, VarianteProduit, Stock, Notification,
    ConfigurationNotification, PaiementConfiguration, ConfigurationLivraison
)

class RegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'exemple@email.com'
        })
    )
    telephone = forms.CharField(
        required=False,
        max_length=15,
        validators=[
            RegexValidator(
                regex=r'^\+?1?\d{9,15}$',
                message="Le numéro de téléphone doit être au format: '+999999999'."
            )
        ],
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '+33612345678'
        })
    )
    adresse = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Votre adresse complète'
        })
    )
    role = forms.ChoiceField(
        choices=User.ROLE_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2', 'telephone', 'adresse', 'role')
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nom d\'utilisateur'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Personnalisation des messages d'aide pour les mots de passe
        self.fields['password1'].help_text = """
        <ul class="password-requirements">
            <li>Votre mot de passe doit contenir au moins 8 caractères.</li>
            <li>Votre mot de passe ne peut pas être entièrement numérique.</li>
            <li>Votre mot de passe ne peut pas être trop courant.</li>
            <li>Votre mot de passe ne peut pas être similaire à vos informations personnelles.</li>
        </ul>
        """
        self.fields['password2'].help_text = "Entrez le même mot de passe que précédemment, pour vérification."
        
        # Ajout des classes Bootstrap aux champs de mot de passe
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Mot de passe'
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirmer le mot de passe'
        })

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Cette adresse email est déjà utilisée.")
        return email

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.telephone = self.cleaned_data['telephone']
        user.adresse = self.cleaned_data['adresse']
        if commit:
            user.save()
        return user

class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'role', 'is_active')

class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ['nom', 'description', 'parent', 'image']
        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nom de la catégorie'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Description de la catégorie'
            }),
            'parent': forms.Select(attrs={
                'class': 'form-select'
            }),
            'image': forms.FileInput(attrs={
                'class': 'form-control'
            })
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Personnaliser le label du champ parent
        self.fields['parent'].label = 'Catégorie parente'
        self.fields['parent'].empty_label = 'Aucune catégorie parente'
        
        # Rendre le champ parent optionnel
        self.fields['parent'].required = False
        
        # Ajouter des messages d'aide
        self.fields['nom'].help_text = 'Le nom de la catégorie sera utilisé dans l\'URL'
        self.fields['description'].help_text = 'Une description détaillée de la catégorie'
        self.fields['parent'].help_text = 'Sélectionnez une catégorie parente si cette catégorie est une sous-catégorie'
        self.fields['image'].help_text = 'Image représentative de la catégorie (format recommandé: 800x600px)'

    def clean_nom(self):
        nom = self.cleaned_data.get('nom')
        if not nom:
            raise forms.ValidationError("Le nom de la catégorie est requis.")
        return nom

    def clean(self):
        cleaned_data = super().clean()
        parent = cleaned_data.get('parent')
        instance = getattr(self, 'instance', None)
        
        # Vérifier qu'une catégorie ne peut pas être sa propre parente
        if parent and instance and parent.id == instance.id:
            raise forms.ValidationError("Une catégorie ne peut pas être sa propre parente.")
        
        # Vérifier qu'une catégorie ne peut pas être parente d'une de ses sous-catégories
        if parent and instance:
            if instance.sous_categories.filter(id=parent.id).exists():
                raise forms.ValidationError("Une catégorie ne peut pas être parente d'une de ses sous-catégories.")
        
        return cleaned_data

class ProduitForm(forms.ModelForm):
    class Meta:
        model = Produit
        fields = [
            'nom', 'code', 'description', 'prix_ht',
            'tva', 'stock_actuel', 'unite', 'image'
        ]
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'Nom du produit'}),
            'code': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'Code produit'}),
            'description': forms.Textarea(attrs={'class': 'form-control rounded-3', 'rows': 3, 'placeholder': 'Description du produit'}),
            'prix_ht': forms.NumberInput(attrs={'class': 'form-control rounded-3', 'step': '0.01'}),
            'tva': forms.NumberInput(attrs={'class': 'form-control rounded-3', 'step': '0.01'}),
            'stock_actuel': forms.NumberInput(attrs={'class': 'form-control rounded-3'}),
            'unite': forms.Select(attrs={'class': 'form-select rounded-3'}),
            'image': forms.FileInput(attrs={'class': 'form-control rounded-3'})
        }

class VarianteProduitForm(forms.ModelForm):
    class Meta:
        model = VarianteProduit
        exclude = ['date_creation', 'date_modification']

class CommandeForm(forms.ModelForm):
    class Meta:
        model = Commande
        fields = ['client', 'methode_paiement', 'notes']
        widgets = {
            'client': forms.Select(attrs={'class': 'form-select'}),
            'methode_paiement': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['client'].queryset = Client.objects.filter(statut='actif')
        self.fields['client'].label = 'Client'
        self.fields['methode_paiement'].label = 'Méthode de paiement'
        self.fields['notes'].label = 'Notes'
        self.fields['notes'].required = False

class CommandeItemForm(forms.ModelForm):
    class Meta:
        model = CommandeItem
        fields = ['produit', 'quantite', 'prix_unitaire', 'tva']
        widgets = {
            'produit': forms.Select(attrs={'class': 'form-select'}),
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'prix_unitaire': forms.NumberInput(attrs={'class': 'form-control', 'min': 0.01, 'step': 0.01}),
            'tva': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100, 'step': 0.01}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['produit'].queryset = Produit.objects.filter(actif=True)
        self.fields['produit'].label = 'Produit'
        self.fields['quantite'].label = 'Quantité'
        self.fields['prix_unitaire'].label = 'Prix unitaire (€)'
        self.fields['tva'].label = 'TVA (%)'
    
    def clean(self):
        cleaned_data = super().clean()
        produit = cleaned_data.get('produit')
        quantite = cleaned_data.get('quantite')
        
        if produit and quantite:
            if quantite > getattr(produit, 'stock_actuel', 0):
                raise forms.ValidationError(
                    f'Stock insuffisant. Stock disponible : {getattr(produit, "stock_actuel", 0)}'
                )
        
        return cleaned_data

CommandeItemFormSet = forms.inlineformset_factory(
    Commande,
    CommandeItem,
    form=CommandeItemForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True
)

class PaiementForm(forms.ModelForm):
    class Meta:
        model = Paiement
        fields = ('montant', 'statut', 'reference')
        widgets = {
            'montant': forms.NumberInput(attrs={'step': '0.01'}),
        }

class PlanForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ('nom', 'description', 'prix', 'periode', 'actif')

class AbonnementForm(forms.ModelForm):
    class Meta:
        model = Abonnement
        fields = ('utilisateur', 'plan', 'statut')

class FactureForm(forms.ModelForm):
    class Meta:
        model = Facture
        fields = ('commande', 'date_echeance', 'statut')

class TwoFactorForm(forms.Form):
    code = forms.CharField(
        label='Code de vérification',
        max_length=6,
        min_length=6,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Entrez le code à 6 chiffres',
            'autocomplete': 'off'
        })
    )

    def clean_code(self):
        code = self.cleaned_data.get('code')
        if not code.isdigit():
            raise forms.ValidationError('Le code doit contenir uniquement des chiffres.')
        return code

class ProgrammeFideliteForm(forms.ModelForm):
    class Meta:
        model = ProgrammeFidelite
        fields = ['nom', 'description', 'points_par_euro', 'montant_minimum', 
                 'date_debut', 'date_fin', 'actif']
        widgets = {
            'date_debut': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'date_fin': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

class CarteFideliteForm(forms.ModelForm):
    class Meta:
        model = CarteFidelite
        fields = ['client', 'programme', 'numero', 'date_expiration', 'actif']
        widgets = {
            'date_expiration': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

class RecompenseForm(forms.ModelForm):
    class Meta:
        model = Recompense
        fields = ['programme', 'nom', 'description', 'points_requis', 'valeur',
                 'stock', 'date_debut', 'date_fin', 'actif']
        widgets = {
            'date_debut': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'date_fin': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

class RetourForm(forms.ModelForm):
    class Meta:
        model = Retour
        fields = ['commande', 'motif']
        widgets = {
            'commande': forms.Select(attrs={'class': 'form-control'}),
            'motif': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }

class TraiterRetourForm(forms.ModelForm):
    class Meta:
        model = Retour
        fields = ['type_traitement', 'montant_rembourse', 'numero_avoir', 'commentaire']
        widgets = {
            'type_traitement': forms.Select(attrs={'class': 'form-control'}),
            'montant_rembourse': forms.NumberInput(attrs={'class': 'form-control'}),
            'numero_avoir': forms.TextInput(attrs={'class': 'form-control'}),
            'commentaire': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['montant_rembourse'].required = False
        self.fields['numero_avoir'].required = False
        self.fields['commentaire'].required = False

    def clean(self):
        cleaned_data = super().clean()
        type_traitement = cleaned_data.get('type_traitement')
        montant_rembourse = cleaned_data.get('montant_rembourse')
        numero_avoir = cleaned_data.get('numero_avoir')

        if type_traitement == 'remboursement' and not montant_rembourse:
            raise forms.ValidationError("Le montant du remboursement est requis pour ce type de traitement.")
        elif type_traitement == 'avoir' and not numero_avoir:
            raise forms.ValidationError("Le numéro d'avoir est requis pour ce type de traitement.")

        return cleaned_data

class ConfigurationGeneraleForm(forms.ModelForm):
    class Meta:
        model = ConfigurationGenerale
        fields = '__all__'

class ConfigurationPaiementForm(forms.ModelForm):
    class Meta:
        model = ConfigurationPaiement
        fields = ['stripe_actif', 'stripe_cle_publique', 'stripe_cle_secrete',
                 'paypal_actif', 'paypal_client_id', 'paypal_secret',
                 'mobile_money_actif', 'mobile_money_providers',
                 'tva_par_defaut', 'frais_transaction']
        widgets = {
            'mobile_money_providers': forms.CheckboxSelectMultiple(),
            'stripe_cle_secrete': forms.PasswordInput(),
            'paypal_secret': forms.PasswordInput(),
        }

class ConfigurationEmailForm(forms.ModelForm):
    class Meta:
        model = ConfigurationEmail
        fields = ['serveur_smtp', 'port_smtp', 'utilisateur_smtp',
                 'mot_de_passe_smtp', 'email_expediteur', 'nom_expediteur',
                 'utiliser_tls']
        widgets = {
            'mot_de_passe_smtp': forms.PasswordInput(),
        }

class ModeleEmailForm(forms.ModelForm):
    class Meta:
        model = ModeleEmail
        fields = ['sujet', 'corps']
        widgets = {
            'corps': forms.Textarea(attrs={'rows': 10}),
        }

class ConfigurationSecuriteForm(forms.ModelForm):
    class Meta:
        model = ConfigurationSecurite
        fields = '__all__'
        widgets = {
            'two_factor_authentication_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'force_2fa_for_staff': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'password_min_length': forms.NumberInput(attrs={'class': 'form-control'}),
            'password_require_uppercase': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'password_require_lowercase': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'password_require_number': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'password_require_special_char': forms.CheckboxInput(attrs={'class': 'minimal'}),
        }

class CheckoutForm(forms.Form):
    adresse = forms.CharField(
        label='Adresse',
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control'})
    )
    code_postal = forms.CharField(
        label='Code postal',
        max_length=10,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    ville = forms.CharField(
        label='Ville',
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    pays = forms.CharField(
        label='Pays',
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    methode_paiement = forms.ChoiceField(
        label='Méthode de paiement',
        choices=[
            ('carte', 'Carte bancaire'),
            ('paypal', 'PayPal'),
            ('mobile_money', 'Mobile Money')
        ],
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
    )
    notes = forms.CharField(
        label='Notes pour la commande',
        required=False,
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control'})
    )
    frais_livraison = forms.DecimalField(
        label='Frais de livraison',
        max_digits=10,
        decimal_places=2,
        widget=forms.HiddenInput()
    )

class AdresseLivraisonForm(forms.ModelForm):
    class Meta:
        model = AdresseLivraison
        fields = ['nom', 'telephone', 'adresse', 'code_postal', 'ville', 'pays', 'instructions', 'par_defaut']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Domicile, Bureau...'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Numéro de téléphone'}),
            'adresse': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Adresse complète'}),
            'code_postal': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Code postal'}),
            'ville': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ville'}),
            'pays': forms.Select(attrs={'class': 'form-select'}),
            'instructions': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Instructions de livraison (optionnel)',
                'rows': 3
            }),
            'par_defaut': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Personnaliser les labels
        self.fields['nom'].label = 'Nom de l\'adresse'
        self.fields['telephone'].label = 'Téléphone'
        self.fields['adresse'].label = 'Adresse'
        self.fields['code_postal'].label = 'Code postal'
        self.fields['ville'].label = 'Ville'
        self.fields['pays'].label = 'Pays'
        self.fields['instructions'].label = 'Instructions de livraison'
        self.fields['par_defaut'].label = 'Définir comme adresse par défaut'

class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ['nom', 'email', 'telephone', 'type_client', 'adresse', 'notes']
        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'form-control rounded-3',
                'placeholder': 'Nom du client'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control rounded-3',
                'placeholder': 'email@exemple.com'
            }),
            'telephone': forms.TextInput(attrs={
                'class': 'form-control rounded-3',
                'placeholder': '+225 0707070707'
            }),
            'type_client': forms.Select(attrs={
                'class': 'form-select rounded-3'
            }),
            'adresse': forms.Textarea(attrs={
                'class': 'form-control rounded-3',
                'rows': 3,
                'placeholder': 'Adresse complète'
            }),
            'notes': forms.Textarea(attrs={
                'class': 'form-control rounded-3',
                'rows': 3,
                'placeholder': 'Notes additionnelles'
            })
        }

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if Client.objects.filter(email=email).exclude(pk=self.instance.pk if self.instance else None).exists():
            raise forms.ValidationError("Cette adresse email est déjà utilisée.")
        return email

    def clean_telephone(self):
        telephone = self.cleaned_data.get('telephone')
        if not telephone.startswith('+'):
            raise forms.ValidationError("Le numéro de téléphone doit commencer par '+' suivi du code pays.")
        return telephone

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get('password'):
            user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user

class MouvementStockAddForm(forms.ModelForm):
    class Meta:
        model = MouvementStock
        fields = ['produit', 'quantite', 'commentaire']
        widgets = {
            'produit': forms.Select(attrs={'class': 'form-control'}),
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'commentaire': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

class MouvementStockEditForm(forms.ModelForm):
    class Meta:
        model = MouvementStock
        fields = ['quantite', 'commentaire']
        widgets = {
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'commentaire': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

class MouvementStockDeleteForm(forms.ModelForm):
    class Meta:
        model = MouvementStock
        fields = []

class StockEntreeForm(forms.ModelForm):
    class Meta:
        model = MouvementStock
        fields = ['produit', 'quantite', 'commentaire']

    def save(self, commit=True, utilisateur=None):
        instance = super().save(commit=False)
        instance.type = 'entree'
        if utilisateur:
            instance.utilisateur = utilisateur
        if commit:
            instance.save()
        return instance

class NotificationSettingsForm(forms.ModelForm):
    class Meta:
        model = ConfigurationNotification
        fields = [
            'email_stock', 'email_commandes', 'email_paiements', 'email_retours',
            'sms_stock', 'sms_commandes', 'sms_paiements', 'sms_retours',
            'notif_stock', 'notif_commandes', 'notif_paiements', 'notif_retours',
            'seuil_stock',
        ]
        labels = {
            'email_stock': "Alertes de stock",
            'email_commandes': "Nouvelles commandes",
            'email_paiements': "Paiements reçus",
            'email_retours': "Demandes de retours",
            'sms_stock': "Alertes de stock",
            'sms_commandes': "Nouvelles commandes",
            'sms_paiements': "Paiements reçus",
            'sms_retours': "Demandes de retours",
            'notif_stock': "Alertes de stock",
            'notif_commandes': "Nouvelles commandes",
            'notif_paiements': "Paiements reçus",
            'notif_retours': "Demandes de retours",
            'seuil_stock': "Seuil d'alerte de stock (%)",
        }
        widgets = {
            'email_stock': forms.CheckboxInput(),
            'email_commandes': forms.CheckboxInput(),
            'email_paiements': forms.CheckboxInput(),
            'email_retours': forms.CheckboxInput(),
            'sms_stock': forms.CheckboxInput(),
            'sms_commandes': forms.CheckboxInput(),
            'sms_paiements': forms.CheckboxInput(),
            'sms_retours': forms.CheckboxInput(),
            'notif_stock': forms.CheckboxInput(),
            'notif_commandes': forms.CheckboxInput(),
            'notif_paiements': forms.CheckboxInput(),
            'notif_retours': forms.CheckboxInput(),
            'seuil_stock': forms.NumberInput(attrs={'class': 'form-control'}),
        }

class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields + ('email', 'first_name', 'last_name')

class PaiementConfigurationForm(forms.ModelForm):
    class Meta:
        model = PaiementConfiguration
        fields = '__all__'
        widgets = {
            'stripe_public_key': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'pk_test_... ou pk_live_...'}),
            'stripe_secret_key': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'sk_test_... ou sk_live_...'}),
            'paypal_client_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Votre Client ID PayPal'}),
            'paypal_client_secret': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Votre Secret Client PayPal'}),
            'stripe_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'paypal_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'paiement_livraison_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'mobile_money_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'mobile_money_info': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Instructions pour le paiement par Mobile Money...'}),
            'virement_bancaire_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'virement_bancaire_info': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Détails du compte bancaire (IBAN, BIC...)'}),
        }

class ConfigurationLivraisonForm(forms.ModelForm):
    class Meta:
        model = ConfigurationLivraison
        fields = '__all__'
        widgets = {
            'livraison_standard_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'cout_livraison_standard': forms.NumberInput(attrs={'class': 'form-control'}),
            'livraison_gratuite_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'seuil_livraison_gratuite': forms.NumberInput(attrs={'class': 'form-control'}),
            'livraison_express_active': forms.CheckboxInput(attrs={'class': 'minimal'}),
            'cout_livraison_express': forms.NumberInput(attrs={'class': 'form-control'}),
        }
        
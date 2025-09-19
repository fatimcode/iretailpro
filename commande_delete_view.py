@login_required
def commande_delete(request, pk):
    commande = get_object_or_404(Commande, pk=pk)
    if request.method == 'POST':
        commande.delete()
        messages.success(request, 'La commande a été supprimée avec succès.')
        return redirect('core:commandes_list')
    return render(request, 'core/commandes/delete.html', {
        'commande': commande,
        'title': f'Supprimer la commande #{commande.numero}'
    }) 
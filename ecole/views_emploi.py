from django import forms
from django.shortcuts import get_object_or_404, redirect, render

from .models import Classe, Horaire
from .outils import BootstrapMixin, admin_requis


class HoraireForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Horaire
        fields = ["classe", "jour", "debut", "fin", "matiere", "prof", "salle"]
        widgets = {
            "debut": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "fin": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }


@admin_requis
def emploi(request):
    classes = Classe.objects.all()
    classe = classes.first()
    if request.GET.get("classe"):
        classe = get_object_or_404(Classe, pk=request.GET["classe"])
    form = HoraireForm(request.POST or None, initial={"classe": classe})
    if form.is_valid():
        seance = form.save()
        return redirect(f"/emploi/?classe={seance.classe_id}")
    seances = Horaire.objects.filter(classe=classe).select_related("prof__user")
    return render(request, "emploi.html", {
        "classes": classes, "classe": classe, "seances": seances, "form": form,
    })

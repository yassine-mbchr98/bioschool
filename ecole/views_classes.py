from django import forms
from django.shortcuts import redirect, render

from .models import Classe
from .outils import BootstrapMixin, admin_requis


class ClasseForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Classe
        fields = ["niveau", "nom"]


@admin_requis
def classes(request):
    form = ClasseForm(request.POST or None)
    if form.is_valid():
        form.save()
        return redirect("classes")
    niveaux = []
    for code, nom in Classe.NIVEAUX:
        niveaux.append((nom, Classe.objects.filter(niveau=code)))
    return render(request, "classes.html", {"form": form, "niveaux": niveaux})

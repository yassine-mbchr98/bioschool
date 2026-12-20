"""الإدارة: حضور الأساتذة ديال النهار، الإشعارات ملي ما كيجيش الأستاذ، والعطل ديال الإعدادية."""
from datetime import date

from django import forms
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from .models import AlerteProf, PointageProf, Vacance
from .outils import BootstrapMixin, admin_requis
from .presence_profs import presence_du_jour, verifier_absences_profs, justification


@admin_requis
def presence_profs(request):
    try:
        jour = date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        jour = date.today()
    if jour == date.today():
        verifier_absences_profs()
    lignes = presence_du_jour(jour)
    for l in lignes:
        if l["alerte"] and not l["alerte"].arrive_le:
            l["justif"] = justification(l["alerte"])
    AlerteProf.objects.filter(jour=jour, vu=False).update(vu=True)          # تشافو
    return render(request, "presence_profs.html", {
        "jour": jour, "lignes": lignes, "vacance": Vacance.du_jour(jour),
        "nb": {e: sum(1 for l in lignes if l["etat"] == e) for e in ("present", "retard", "absent", "excuse")},
        "entrees": PointageProf.objects.filter(date_heure__date=jour).select_related("prof__user"),
    })


@admin_requis
@require_POST
def alerte_vue(request, pk):
    AlerteProf.objects.filter(pk=pk).update(vu=True)
    return JsonResponse({"ok": True})


def alerte_json(a):
    h = a.horaire
    return {"id": a.pk, "prof": str(a.prof), "classe": h.classe.nom, "matiere": gettext(h.matiere),
            "debut": h.debut.strftime("%H:%M"), "fin": h.fin.strftime("%H:%M"),
            "arrive": a.arrive_le.strftime("%H:%M") if a.arrive_le else ""}


class VacanceForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Vacance
        fields = ["titre", "date_debut", "date_fin"]
        widgets = {"date_debut": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "date_fin": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean(self):
        d = super().clean()
        if d.get("date_debut") and d.get("date_fin") and d["date_fin"] < d["date_debut"]:
            raise forms.ValidationError(_("تاريخ النهاية قبل تاريخ البداية."))
        return d


@admin_requis
def vacances(request, pk=None):
    vacance = get_object_or_404(Vacance, pk=pk) if pk else None
    form = VacanceForm(request.POST or None, instance=vacance)
    if form.is_valid():
        form.save()
        messages.success(request, gettext("تم حفظ العطلة."))
        return redirect("vacances")
    return render(request, "vacances.html", {"form": form, "vacance": vacance, "liste": Vacance.objects.all(),
                                             "aujourdhui": date.today()})


@admin_requis
@require_POST
def vacance_supprimer(request, pk):
    get_object_or_404(Vacance, pk=pk).delete()
    messages.success(request, gettext("تم حذف العطلة."))
    return redirect("vacances")

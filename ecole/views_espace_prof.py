from datetime import date

from django import forms
from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from .absences_profs import chevauche, seances_concernees
from .models import AbsenceProf, Classe, Horaire, Vacance
from .outils import BootstrapMixin, prof_requis, verifier_fichier
from .presence_profs import alertes_a_justifier, verifier_si_besoin
from .statistiques import statistiques


def classes_du_prof(prof):
    return Classe.objects.filter(horaire__prof=prof).distinct()


@prof_requis
def prof_accueil(request):
    """فضاء الأستاذ: الأقسام ديالو، الحصص ديال اليوم، وشكون غاب آخر حصة."""
    prof = request.user.professeur
    verifier_si_besoin()
    return render(request, "prof_accueil.html", {
        "alertes": alertes_a_justifier(prof),
        "stats": [statistiques(c) for c in classes_du_prof(prof)],
        "seances": Horaire.objects.filter(prof=prof, jour=date.today().isoweekday())
                                  .select_related("classe").order_by("debut"),
        "aujourdhui": date.today(),
        "vacance": Vacance.du_jour(date.today()),
        "vacances": Vacance.objects.filter(date_fin__gte=date.today())[:6],
    })


@prof_requis
def prof_classe(request, pk):
    classe = get_object_or_404(classes_du_prof(request.user.professeur), pk=pk)
    return render(request, "prof_classe.html", {"s": statistiques(classe, avec_eleves=True), "classe": classe})


class AbsenceProfForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = AbsenceProf
        fields = ["date_debut", "date_fin", "motif", "fichier"]
        widgets = {"date_debut": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "date_fin": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "motif": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"fichier": _("PDF أو صورة (JPG، PNG)، 5 ميغا على الأكثر.")}

    def __init__(self, *args, prof=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.prof = prof

    def clean_fichier(self):
        return verifier_fichier(self.cleaned_data["fichier"])

    def clean(self):
        d = super().clean()
        debut, fin = d.get("date_debut"), d.get("date_fin")
        if debut and fin:
            if fin < debut:
                self.add_error("date_fin", _("تاريخ النهاية يجب أن يكون بعد تاريخ البداية."))
            elif chevauche(self.prof, debut, fin):
                raise forms.ValidationError(_("لديك طلب غياب آخر في هذه المدة."))
        return d


@prof_requis
def prof_absences(request):
    """الأستاذ كيطلب الغياب (المدة + الوثيقة)، وكيشوف القرار ديال الإدارة."""
    prof = request.user.professeur
    initial = {}
    try:
        jour = date.fromisoformat(request.GET.get("jour", ""))
        initial = {"date_debut": jour, "date_fin": jour}      # جاي من «برر هاد الغياب»
    except ValueError:
        pass
    form = AbsenceProfForm(request.POST or None, request.FILES or None, prof=prof, initial=initial)
    if request.method == "POST" and form.is_valid():
        absence = form.save(commit=False)
        absence.prof = prof
        absence.save()
        messages.success(request, gettext("تم إرسال طلب الغياب، وستراجعه الإدارة."))
        return redirect("prof_absences")
    liste = list(AbsenceProf.objects.filter(prof=prof))
    nouvelles = [a for a in liste if not a.vu_par_prof]
    for a in liste:
        a.classes = sorted({s.classe.nom for s in seances_concernees(a)})
    reponse = render(request, "prof_absences.html", {"form": form, "liste": liste, "nouvelles": nouvelles,
                                                     "alertes": alertes_a_justifier(prof)})
    AbsenceProf.objects.filter(prof=prof, vu_par_prof=False).update(vu_par_prof=True)     # تشافو
    return reponse


def fichier_absence_prof(request, pk):
    """الوثيقة ما كتبانش غير للإدارة وللأستاذ مول الطلب."""
    a = get_object_or_404(AbsenceProf, pk=pk)
    u = request.user
    autorise = u.is_authenticated and (u.is_staff or getattr(getattr(u, "professeur", None), "pk", None) == a.prof_id)
    if not autorise or not a.fichier:
        raise Http404
    return FileResponse(a.fichier.open("rb"), filename=a.fichier.name.rsplit("/", 1)[-1])

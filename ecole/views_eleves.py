from datetime import date

from django import forms
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from .massar import lire_massar
from .models import Classe, Eleve, Professeur
from .outils import BootstrapMixin, admin_requis, numeros_secondaires, prochain_numero, verifier_empreinte
from .statistiques import absences_annee, bloque


class EleveForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Eleve
        fields = ["prenom", "nom", "sexe", "cne", "classe", "empreinte_id", "empreinte2_id", "date_naissance"]
        help_texts = {"empreinte2_id": _("اختياري: إصبع ثانٍ لنفس التلميذ، برقم آخر في الجهاز.")}
        widgets = {"date_naissance": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean_empreinte_id(self):
        numero = self.cleaned_data["empreinte_id"]
        verifier_empreinte(numero, eleve=self.instance)
        return numero

    def clean_empreinte2_id(self):
        if "empreinte2_id" not in self.data:       # التطبيق ما كيصيفطش هاد الخانة: كيبقى الرقم القديم
            return self.instance.empreinte2_id
        numero = self.cleaned_data["empreinte2_id"]
        verifier_empreinte(numero, eleve=self.instance)
        return numero

    def clean(self):
        d = super().clean()
        if d.get("empreinte_id") and d.get("empreinte_id") == d.get("empreinte2_id"):
            self.add_error("empreinte2_id", _("الرقم الثاني يجب أن يختلف عن الأول."))
        return d


class ImportForm(BootstrapMixin, forms.Form):
    fichier = forms.FileField(label=_("ملف Excel من مسار"))
    classe = forms.ModelChoiceField(Classe.objects.all(), required=False, empty_label=_("كما في الملف"),
                                    label=_("القسم"))


@admin_requis
def eleves(request):
    liste = Eleve.objects.select_related("classe")
    q = request.GET.get("q", "")
    classe = request.GET.get("classe", "")
    if q:
        liste = liste.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(cne__icontains=q))
    if classe:
        liste = liste.filter(classe_id=classe)
    compte = {}
    for c in Classe.objects.filter(pk__in=liste.values("classe")):
        compte.update({e.pk: n for e, n in absences_annee(c).items()})
    lignes = [(e, compte.get(e.pk, 0), bloque(compte.get(e.pk, 0))) for e in liste]
    if request.GET.get("bloques"):
        lignes = [ligne for ligne in lignes if ligne[2]]
    return render(request, "eleves.html", {
        "lignes": lignes, "classes": Classe.objects.all(), "q": q, "classe": classe,
        "bloques": request.GET.get("bloques", ""), "sans_empreinte": liste.filter(empreinte_id=None).count(),
    })


@admin_requis
def eleve_form(request, pk=None):
    eleve = get_object_or_404(Eleve, pk=pk) if pk else None
    form = EleveForm(request.POST or None, instance=eleve)
    if form.is_valid():
        form.save()
        messages.success(request, gettext("تم حفظ التلميذ."))
        return redirect("eleves")
    return render(request, "eleve_form.html", {"form": form, "eleve": eleve})


@admin_requis
@require_POST
def eleve_supprimer(request, pk):
    get_object_or_404(Eleve, pk=pk).delete()
    messages.success(request, gettext("تم حذف التلميذ."))
    return redirect("eleves")


@admin_requis
@require_POST
def eleve_debloquer(request, pk):
    """الإدارة كتسمح لتلميذ ممنوع: الغياب كيتحسب من جديد من اليوم."""
    eleve = get_object_or_404(Eleve, pk=pk)
    eleve.absences_depuis = date.today()
    eleve.save(update_fields=["absences_depuis"])
    messages.success(request, gettext("تم السماح لـ %(nom)s بالدخول.") % {"nom": eleve})
    return redirect(request.POST.get("suivant") or "eleves")


def importer(form):
    """كيقرا لائحة مسار (form صالح). التلاميذ الجداد كيتزادو، واللي كاينين كيتحدثو (رقم البصمة كيبقى).
    كترجع (القسم، الجداد، اللي تحدثو)، ولا None والخطأ مكتوب فـ form. الموقع والتطبيق كيستعملوها."""
    try:
        nom_classe, lignes = lire_massar(form.cleaned_data["fichier"])
    except Exception:
        form.add_error("fichier", _("هذا الملف ليس لائحة تلاميذ من مسار."))
        return None
    classe = form.cleaned_data["classe"]
    niveau = nom_classe.split("-")[0].upper()
    if classe is None and niveau in dict(Classe.NIVEAUX):
        classe, _cree = Classe.objects.get_or_create(nom=nom_classe, defaults={"niveau": niveau})
    if classe is None:
        form.add_error("classe", _("لم نتعرف على القسم في الملف: اختره من اللائحة."))
        return None
    if not lignes:
        form.add_error("fichier", _("لا يوجد أي تلميذ في هذا الملف."))
        return None
    crees = 0
    for ligne in lignes:
        _eleve, cree = Eleve.objects.update_or_create(cne=ligne.pop("cne"), defaults={**ligne, "classe": classe})
        crees += cree
    return classe, crees, len(lignes) - crees


@admin_requis
def importer_massar(request):
    """كنقراو لائحة مسار، ومن بعد كنمشيو لأرقام البصمات ديال القسم."""
    form = ImportForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        resultat = importer(form)
        if resultat:
            classe, crees, maj = resultat
            messages.success(request, gettext("%(classe)s: %(crees)s تلميذ جديد و %(maj)s تحديث.")
                             % {"classe": classe, "crees": crees, "maj": maj})
            return redirect("empreintes", pk=classe.pk)
    return render(request, "import_massar.html", {"form": form})


@admin_requis
def empreintes(request, pk):
    """أرقام البصمات ديال قسم كامل فصفحة وحدة."""
    classe = get_object_or_404(Classe, pk=pk)
    eleves = list(classe.eleve_set.order_by("nom", "prenom"))
    pris = set(Eleve.objects.exclude(classe=classe).exclude(empreinte_id=None).values_list("empreinte_id", flat=True))
    pris |= set(Professeur.objects.exclude(empreinte_id=None).values_list("empreinte_id", flat=True))
    pris |= numeros_secondaires()                  # v10: الأرقام الثانية وأرقام الإدارة
    erreurs = {}
    if request.method == "POST":
        if "auto" in request.POST:                 # كل تلميذ بلا رقم كياخد أول رقم خاوي
            utilises = pris | {e.empreinte_id for e in eleves if e.empreinte_id}
            n = 1
            for e in eleves:
                if e.empreinte_id is None:
                    while n in utilises:
                        n += 1
                    e.empreinte_id = n
                    utilises.add(n)
        else:
            vus = set()
            for e in eleves:
                valeur = request.POST.get(f"e{e.pk}", "").strip()
                numero = int(valeur) if valeur.isdigit() and int(valeur) > 0 else None
                if valeur and numero is None:
                    erreurs[e.pk] = gettext("رقم غير صحيح.")
                elif numero is not None and (numero in pris or numero in vus):
                    erreurs[e.pk] = gettext("رقم البصمة مستعمل من قبل.")
                e.empreinte_id = numero
                if numero:
                    vus.add(numero)
        if not erreurs:
            for e in eleves:
                Eleve.objects.filter(pk=e.pk).update(empreinte_id=None)
            for e in eleves:
                e.save(update_fields=["empreinte_id"])
            messages.success(request, gettext("تم حفظ أرقام البصمات."))
            return redirect("empreintes", pk=classe.pk)
    return render(request, "empreintes.html", {
        "classe": classe, "lignes": [(e, erreurs.get(e.pk)) for e in eleves],
        "manquants": sum(1 for e in eleves if e.empreinte_id is None), "prochain": prochain_numero(),
    })

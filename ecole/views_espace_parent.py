"""فضاء ولي الأمر: الأبناء، الغياب، الإشعارات، استعمال الزمن، وإرسال المبرر."""
from datetime import date

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import get_language, gettext
from django.utils.translation import gettext_lazy as _

from .models import Horaire, Justificatif, Notification, Vacance
from .absences_profs import matieres_absence, seances_manquees
from .assistant import HISTORIQUE_MAX, repondre
from .outils import BootstrapMixin, parent_requis, verifier_fichier
from .parents import etat_aujourdhui, justificatif_requis, mettre_a_jour_notifications
from .presence_profs import verifier_si_besoin
from .procedure_absences import ACTIONS, synchroniser_si_besoin
from .statistiques import absences_detail, absences_eleve, bloque, debut_annee, details_absences, en_heures


class JustificatifForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Justificatif
        fields = ["fichier", "motif"]
        widgets = {"motif": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"fichier": _("PDF أو صورة (JPG، PNG)، 5 ميغا على الأكثر.")}

    def clean_fichier(self):
        return verifier_fichier(self.cleaned_data["fichier"])


@parent_requis
def parent_accueil(request):
    parent = request.user.parent
    verifier_si_besoin()                                 # شي أستاذ ما جاش لحصة؟
    synchroniser_si_besoin()                             # مسطرة الغياب
    mettre_a_jour_notifications(parent)
    aujourdhui = date.today()
    enfants = []
    for e in parent.enfants.select_related("classe"):
        nb = absences_eleve(e, aujourdhui)
        enfants.append({"eleve": e, "absences": nb, "bloque": bloque(nb),
                        "annee": en_heures(round(sum(h for _j, h in absences_detail(e, debut_annee(aujourdhui), aujourdhui)) * 60)),
                        "aujourdhui": etat_aujourdhui(e, aujourdhui),
                        "justificatif": justificatif_requis(e, aujourdhui)})
    notifications = list(Notification.objects.filter(parent=parent)
                         .select_related("eleve__classe", "absence_prof__prof__user",
                                         "alerte_prof__prof__user", "alerte_prof__horaire", "mesure")[:30])
    for n in notifications:
        if n.type == "prof_absent" and n.absence_prof:
            n.matieres = ("، " if get_language() == "ar" else ", ").join(gettext(m) for m in matieres_absence(n.absence_prof, n.eleve.classe))
            n.seances = seances_manquees(n.absence_prof, n.eleve.classe)     # غير الأيام اللي عندو فيهم معاه
        elif n.type == "mesure_absence" and n.mesure:
            n.action = ACTIONS[n.mesure.etape][0]
        elif n.type in ("avertissement", "bloque") and n.depuis:  # الأيام اللي غاب فيهم (للتفاصيل)
            n.details = details_absences(n.eleve, n.depuis, n.jour)
    reponse = render(request, "parent_accueil.html", {
        "enfants": enfants, "notifications": notifications, "aujourdhui": aujourdhui,
        "vacances": Vacance.objects.filter(date_fin__gte=aujourdhui)[:6]})
    Notification.objects.filter(parent=parent, lu=False).update(lu=True)     # تشافو
    return reponse


@parent_requis
def parent_enfant(request, pk):
    parent = request.user.parent
    eleve = get_object_or_404(parent.enfants.select_related("classe"), pk=pk)
    aujourdhui = date.today()
    form = JustificatifForm(request.POST or None, request.FILES or None)
    requis = justificatif_requis(eleve, aujourdhui)
    if request.method == "POST" and form.is_valid():
        j = form.save(commit=False)
        j.eleve, j.parent = eleve, parent
        j.depuis, j.nb_absences = eleve.absences_depuis, round(absences_eleve(eleve, aujourdhui))
        j.save()
        messages.success(request, gettext("تم إرسال المبرر، وستراجعه الإدارة."))
        return redirect("parent_enfant", pk=eleve.pk)
    nb = absences_eleve(eleve, aujourdhui)
    return render(request, "parent_enfant.html", {
        "eleve": eleve, "form": form, "requis": requis, "absences": nb, "bloque": bloque(nb),
        "seances": Horaire.objects.filter(classe=eleve.classe).select_related("prof__user"),
        "jours_absence": list(reversed(absences_detail(eleve, debut_annee(aujourdhui), aujourdhui))),
        "justificatifs": Justificatif.objects.filter(eleve=eleve),
        "aujourdhui": etat_aujourdhui(eleve, aujourdhui),
    })


@parent_requis
def parent_assistant(request):
    """المساعد (الزر العائم): المحادثة كتتحفظ فالـ session (آخر الرسائل فقط)."""
    if request.method != "POST":
        return redirect("parent_accueil")
    if request.POST.get("effacer"):
        request.session["assistant"] = []
        return JsonResponse({"ok": True})
    question = (request.POST.get("message") or "").strip()[:1000]
    if not question:
        return JsonResponse({"erreur": gettext("اكتب سؤالك أولاً.")}, status=400)
    cle = f"assistant:{request.user.pk}:{date.today().isoformat()}"
    nb = cache.get(cle, 0)
    if nb >= settings.ASSISTANT_QUESTIONS_PAR_JOUR:
        return JsonResponse({"erreur": gettext("بلغت الحد الأقصى للأسئلة اليوم. حاول غداً.")}, status=429)
    cache.set(cle, nb + 1, 60 * 60 * 24)
    historique = request.session.get("assistant", []) + [{"role": "user", "content": question}]
    resultat = repondre(request.user.parent, historique)
    historique.append({"role": "assistant", "content": resultat["reponse"], "liens": resultat["liens"]})
    request.session["assistant"] = historique[-HISTORIQUE_MAX:]
    return JsonResponse(resultat)

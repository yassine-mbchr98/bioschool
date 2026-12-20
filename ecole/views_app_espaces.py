"""تطبيق الهاتف: فضاء الأستاذ (الأقسام، حصص اليوم، طلبات الغياب، الحصص اللي خاصو يبررها) وفضاء ولي الأمر
(الأبناء، الإشعارات، استعمال الزمن، المبرر، المساعد). نفس القواعد ونفس الكتابة ديال الموقع."""
import re
from datetime import date

from django.conf import settings
from django.core.cache import cache
from django.template.defaultfilters import floatformat
from django.urls import reverse
from django.utils.formats import date_format
from django.utils.translation import get_language, gettext
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .absences_profs import matieres_absence, seances_concernees, seances_manquees
from .assistant import HISTORIQUE_MAX
from .assistant import repondre as repondre_assistant
from .models import AbsenceProf, Horaire, Justificatif, Notification, Vacance
from .parents import etat_aujourdhui, justificatif_requis, mettre_a_jour_notifications
from .presence_profs import alertes_a_justifier, verifier_si_besoin
from .procedure_absences import ACTIONS, synchroniser_si_besoin
from .statistiques import absences_detail, absences_eleve, bloque, debut_annee, details_absences, en_heures, statistiques
from .views_app import api, donnees, erreur, formulaire_invalide, infos_porte, lien, repondre
from .views_espace_parent import JustificatifForm
from .views_espace_prof import AbsenceProfForm, classes_du_prof


def _jour(j):
    return date_format(j, "l j F") if j else ""


def _heure(t):
    return t.strftime("%H:%M") if t else ""


def _vacances(aujourdhui):
    """العطل اللي جايين (ولا دابا)، بحال «_vacances_a_venir.html» فالموقع."""
    return [{"titre": v.titre, "debut": _jour(v.date_debut), "fin": _jour(v.date_fin), "nb_jours": v.nb_jours,
             "en_cours": v.date_debut <= aujourdhui} for v in Vacance.objects.filter(date_fin__gte=aujourdhui)[:6]]


def _stats(c):
    """الإحصائيات ديال قسم (بحال بطاقة القسم فالموقع)."""
    s = statistiques(c)
    s["veille"]["texte"] = _jour(s["veille"]["date"])
    return s


# ---------------------------------------------------------------- الأستاذ
def _alertes(prof):
    """الحصص اللي ما حلش فيها الباب وخاصو يبررها فـ 24 ساعة (بحال «_alertes_prof.html» فالموقع)."""
    lignes = []
    for a in alertes_a_justifier(prof):
        h, j = a.horaire, a.justif
        lignes.append({"id": a.pk, "jour": a.jour.isoformat(), "jour_texte": _jour(a.jour), "debut": _heure(h.debut),
                       "fin": _heure(h.fin), "classe": h.classe.nom, "matiere": gettext(h.matiere), "etat": j["etat"],
                       "limite": j["limite"].strftime("%d/%m %H:%M"),
                       "refuse": bool(j["demande"] and j["demande"].statut == "refuse")})
    return lignes


@api("prof")
@require_GET
def prof_accueil(request):
    """الأقسام ديالو، الحصص ديال اليوم، الحصص اللي خاصو يبررها، وشحال من قرار جديد على طلبات الغياب."""
    prof = request.user.professeur
    verifier_si_besoin()                                  # واش ما حلش الباب لشي حصة؟ (بحال الموقع)
    aujourdhui = date.today()
    seances = Horaire.objects.filter(prof=prof, jour=aujourdhui.isoweekday()).select_related("classe").order_by("debut")
    return repondre({
        "nom": request.user.get_full_name() or request.user.username,
        "date": date_format(aujourdhui, "l j F"),
        "classes": [_stats(c) for c in classes_du_prof(prof)],
        "seances": [{"debut": _heure(s.debut), "fin": _heure(s.fin), "classe": s.classe.nom, "classe_id": s.classe_id,
                     "matiere": gettext(s.matiere), "salle": s.salle} for s in seances],
        "decisions": AbsenceProf.objects.filter(prof=prof, vu_par_prof=False).count(),
        "alertes": _alertes(prof),
        "porte": infos_porte(request.user),                 # v7: «فتح الباب»
        "vacance": getattr(Vacance.du_jour(aujourdhui), "titre", ""),
        "vacances": _vacances(aujourdhui),
    })


@api("prof")
@require_http_methods(["GET", "POST"])
def prof_absences(request):
    """GET: الطلبات ديالو (والقرارات الجداد كيتحسبو تشافو). POST: طلب جديد (المدة، السبب، الوثيقة)."""
    prof = request.user.professeur
    if request.method == "POST":
        form = AbsenceProfForm(request.POST, request.FILES, prof=prof)
        if not form.is_valid():
            return formulaire_invalide(form)
        a = form.save(commit=False)
        a.prof = prof
        a.save()
        return repondre({"id": a.pk, "message": gettext("تم إرسال طلب الغياب، وستراجعه الإدارة.")}, 201)
    liste = [{
        "id": a.pk, "debut": a.date_debut.strftime("%d/%m/%Y"), "fin": a.date_fin.strftime("%d/%m/%Y"),
        "nb_jours": a.nb_jours, "motif": a.motif, "classes": sorted({s.classe.nom for s in seances_concernees(a)}),
        "statut": a.statut, "remarque": a.remarque, "nouvelle": not a.vu_par_prof,
        "envoye_le": a.envoye_le.strftime("%d/%m/%Y"),
        "fichier": lien(request.user, "absence", a.pk) if a.fichier else "",
    } for a in AbsenceProf.objects.filter(prof=prof)]
    AbsenceProf.objects.filter(prof=prof, vu_par_prof=False).update(vu_par_prof=True)     # تشافو
    return repondre({"absences": liste, "alertes": _alertes(prof)})


# ---------------------------------------------------------------- ولي الأمر
def _details(n):
    """الأيام اللي غاب فيهم (الإنذار والمنع)، كل نهار فسطر (بحال _details_absences.html)."""
    genres = {"complet": gettext("يوم كامل"), "matin": gettext("نصف يوم (الصباح)"),
              "apres_midi": gettext("نصف يوم (المساء)")}
    lignes = []
    for d in details_absences(n.eleve, n.depuis, n.jour):
        plages = "، ".join(f"⁦{debut}–{fin}⁩" for debut, fin in d["plages"])
        genre = genres.get(d["genre"], "")
        heures = gettext("%(h)s ساعات") % {"h": d["heures"]}
        lignes.append(f"{_jour(d['jour'])}: {genre} {plages} ({heures})".replace("  ", " "))
    return lignes


def _notification(n):
    """إشعار: النوع، النص (نفس الكتابة ديال الموقع)، والتفاصيل."""
    nom, heure = str(n.eleve), _heure(n.heure)
    d = {"id": n.pk, "type": n.type, "titre": str(n.get_type_display()), "eleve_id": n.eleve_id, "lu": n.lu,
         "date": n.cree_le.strftime("%d/%m/%Y %H:%M"), "details": [], "justifier": False}
    if n.type == "absence":
        texte = gettext("%(nom)s تغيب %(h)s ساعات يوم %(jour)s.") % {"nom": nom, "jour": _jour(n.jour), "h": n.minutes}
    elif n.type == "justificatif":
        texte = gettext("%(nom)s بلغ الحد الأقصى لساعات الغياب: أرسل مبرراً.") % {"nom": nom}
        d["justifier"] = True
    elif n.type == "prof_absent" and n.absence_prof:
        a = n.absence_prof
        sep = "، " if get_language() == "ar" else ", "
        texte = (gettext("الأستاذ(ة) %(prof)s غائب(ة) من %(debut)s إلى %(fin)s: لن يدرس %(nom)s مادة %(matiere)s "
                         "خلال هذه المدة.")
                 % {"prof": a.prof, "debut": _jour(a.date_debut), "fin": _jour(a.date_fin), "nom": nom,
                    "matiere": sep.join(gettext(m) for m in matieres_absence(a, n.eleve.classe))})
        d["details"] = [f"{_jour(j)}: ⁦{_heure(debut)}–{_heure(fin)}⁩ ({gettext(matiere)})"
                        for j, debut, fin, matiere in seances_manquees(a, n.eleve.classe)]
    elif n.type == "prof_non_arrive" and n.alerte_prof:
        h = n.alerte_prof.horaire
        texte = (gettext("%(nom)s لم يدرس حصة %(matiere)s (%(debut)s–%(fin)s) لأن الأستاذ(ة) %(prof)s لم يحضر. "
                         "لن تُحسب هذه الحصة غياباً.")
                 % {"prof": n.alerte_prof.prof, "matiere": gettext(h.matiere), "debut": _heure(h.debut),
                    "fin": _heure(h.fin), "nom": nom})
        if n.alerte_prof.arrive_le:
            d["fin"] = gettext("وصل متأخراً على الساعة %(h)s.") % {"h": _heure(n.alerte_prof.arrive_le)}
    elif n.type == "mesure_absence" and n.mesure:
        texte = (gettext("%(nom)s: %(j)s أيام غياب غير مبرر.")
                 % {"nom": nom, "j": floatformat(n.mesure.jours, "-1")})
        d["titre"] = f"{gettext('مسطرة الغياب')}: {n.mesure.get_etape_display()}"
        d["fin"] = str(ACTIONS[n.mesure.etape][0])
    elif n.type == "justif_accepte":
        texte = gettext("تم قبول مبرر %(nom)s. سيُفتح له الباب.") % {"nom": nom}
    elif n.type == "entree":
        texte = gettext("%(nom)s دخل إلى المؤسسة في الوقت على الساعة %(heure)s.") % {"nom": nom, "heure": heure}
    elif n.type == "retard":
        texte = (gettext("%(nom)s وصل متأخراً بـ %(m)s دقائق (الساعة %(heure)s). سمحت له الإدارة بالدخول.")
                 % {"nom": nom, "heure": heure, "m": n.minutes})
    elif n.type == "bloque":
        texte = (gettext("%(nom)s تغيب %(m)s ساعات:") % {"nom": nom, "m": n.minutes})
        d["details"] = _details(n) if n.depuis else []
        d["fin"] = (gettext("هو أمام الباب منذ الساعة %(heure)s، ولن يُفتح له حتى ترسلوا مبرراً وتقبله الإدارة. "
                            "لم يتم الإدلاء بالمبرر بعد.") % {"heure": heure})
        d["justifier"] = True
    elif n.type == "avertissement":
        texte = (gettext("%(nom)s تغيب %(m)s ساعات:") % {"nom": nom, "m": n.minutes})
        d["details"] = _details(n) if n.depuis else []
        d["fin"] = (gettext("سمحت له الإدارة بالدخول على الساعة %(heure)s مع إنذار. المرة القادمة يجب إرسال مبرر.")
                    % {"heure": heure})
    elif n.type == "entree_refusee":
        texte = gettext("رفضت الإدارة دخول %(nom)s على الساعة %(heure)s.") % {"nom": nom, "heure": heure}
    else:
        texte = gettext("تم رفض مبرر %(nom)s. اطّلع على الملاحظة وأرسل مبرراً آخر.") % {"nom": nom}
    d["texte"] = texte
    return d


def _enfant(e, aujourdhui):
    nb = absences_eleve(e, aujourdhui)
    return {"id": e.pk, "nom": str(e), "prenom": e.prenom, "classe": e.classe.nom, "absences": nb, "bloque": bloque(nb),
            "annee": en_heures(round(sum(h for _j, h in absences_detail(e, debut_annee(aujourdhui), aujourdhui)) * 60)),
            "aujourdhui": etat_aujourdhui(e, aujourdhui), "justificatif": justificatif_requis(e, aujourdhui)}


@api("parent")
@require_GET
def parent_accueil(request):
    """الأبناء (الحالة ديال اليوم، ساعات الغياب، واش خاص مبرر)، وشحال من إشعار جديد."""
    parent = request.user.parent
    mettre_a_jour_notifications(parent)
    verifier_si_besoin()                                  # شي أستاذ ما جاش لحصة؟ (بحال الموقع)
    synchroniser_si_besoin()                              # مسطرة الغياب
    aujourdhui = date.today()
    return repondre({
        "nom": request.user.get_full_name() or request.user.username,
        "enfants": [_enfant(e, aujourdhui) for e in parent.enfants.select_related("classe")],
        "non_lues": Notification.objects.filter(parent=parent, lu=False).count(),
        "max": settings.ABSENCES_MAX,
        "vacances": _vacances(aujourdhui),
    })


@api("parent")
@require_GET
def parent_notifications(request):
    """آخر 30 إشعار. من بعد كيتحسبو تقراو (بحال الموقع)."""
    parent = request.user.parent
    mettre_a_jour_notifications(parent)
    verifier_si_besoin()
    synchroniser_si_besoin()
    liste = [_notification(n) for n in Notification.objects.filter(parent=parent)
             .select_related("eleve__classe", "absence_prof__prof__user", "alerte_prof__prof__user",
                             "alerte_prof__horaire", "mesure")[:30]]
    Notification.objects.filter(parent=parent, lu=False).update(lu=True)     # تشافو
    return repondre({"notifications": liste})


@api("parent")
@require_GET
def parent_enfant(request, pk):
    """تلميذ واحد: استعمال الزمن، أيام الغياب، المبرر، والمبررات المرسلة."""
    parent = request.user.parent
    e = parent.enfants.select_related("classe").filter(pk=pk).first()
    if e is None:
        return erreur("introuvable", gettext("هذا التلميذ غير مرتبط بحسابك."), 404)
    aujourdhui = date.today()
    d = _enfant(e, aujourdhui)
    d["emploi"] = [{"jour": s.jour, "jour_nom": str(s.get_jour_display()), "debut": _heure(s.debut), "fin": _heure(s.fin),
                    "matiere": gettext(s.matiere), "prof": str(s.prof) if s.prof else "", "salle": s.salle}
                   for s in Horaire.objects.filter(classe=e.classe).select_related("prof__user")]
    d["jours_absence"] = [{"jour": _jour(j), "heures": h}
                          for j, h in reversed(absences_detail(e, debut_annee(aujourdhui), aujourdhui))]
    d["justificatifs"] = [{"id": j.pk, "envoye_le": j.envoye_le.strftime("%d/%m/%Y"), "statut": j.statut,
                           "motif": j.motif, "remarque": j.remarque,
                           "fichier": lien(request.user, "justificatif", j.pk) if j.fichier else ""}
                          for j in Justificatif.objects.filter(eleve=e)]
    return repondre(d)


@api("parent")
@require_POST
def parent_justificatif(request, pk):
    """إرسال المبرر (الملف + السبب). غير ملي كيكون خاص (بحال الموقع)."""
    parent = request.user.parent
    e = parent.enfants.select_related("classe").filter(pk=pk).first()
    if e is None:
        return erreur("introuvable", gettext("هذا التلميذ غير مرتبط بحسابك."), 404)
    aujourdhui = date.today()
    if not justificatif_requis(e, aujourdhui):
        return erreur("pas_requis", gettext("لا حاجة لمبرر الآن: لم يبلغ الحد الأقصى، أو المبرر عند الإدارة."))
    form = JustificatifForm(request.POST, request.FILES)
    if not form.is_valid():
        return formulaire_invalide(form)
    j = form.save(commit=False)
    j.eleve, j.parent = e, parent
    j.depuis, j.nb_absences = e.absences_depuis, round(absences_eleve(e, aujourdhui))
    j.save()
    return repondre({"id": j.pk, "message": gettext("تم إرسال المبرر، وستراجعه الإدارة.")}, 201)


LIEN_ENFANT = re.compile(r"/parent/enfants/(\d+)/(?:#(\w+))?")


def _lien_app(lien_site):
    """الروابط ديال المساعد (صفحات الموقع) → الشاشات ديال التطبيق."""
    m = LIEN_ENFANT.search(lien_site.get("url", ""))
    if m:
        return {"texte": lien_site["texte"], "ecran": "enfant", "id": int(m.group(1)), "section": m.group(2) or ""}
    if lien_site.get("url", "").startswith(reverse("mot_de_passe")):
        return {"texte": lien_site["texte"], "ecran": "mot_de_passe", "id": None, "section": ""}
    return {"texte": lien_site["texte"], "ecran": "notifications", "id": None, "section": ""}


@api("parent")
@require_http_methods(["GET", "POST"])
def parent_assistant(request):
    """المساعد: GET المحادثة، POST {"message": "..."} ولا {"effacer": true}. نفس المساعد ونفس الحد ديال الموقع."""
    cle_historique = f"assistant-app:{request.user.pk}"
    if request.method == "GET":
        return repondre({"historique": cache.get(cle_historique, [])})
    d = donnees(request)
    if d.get("effacer"):
        cache.delete(cle_historique)
        return repondre({"ok": True})
    question = str(d.get("message") or "").strip()[:1000]
    if not question:
        return erreur("vide", gettext("اكتب سؤالك أولاً."))
    cle = f"assistant:{request.user.pk}:{date.today().isoformat()}"        # نفس العداد ديال الموقع
    nb = cache.get(cle, 0)
    if nb >= settings.ASSISTANT_QUESTIONS_PAR_JOUR:
        return erreur("limite", gettext("بلغت الحد الأقصى للأسئلة اليوم. حاول غداً."), 429)
    cache.set(cle, nb + 1, 60 * 60 * 24)
    historique = cache.get(cle_historique, []) + [{"role": "user", "content": question}]
    resultat = repondre_assistant(request.user.parent, historique)
    liens = [_lien_app(x) for x in resultat["liens"]]
    historique.append({"role": "assistant", "content": resultat["reponse"], "liens": liens})
    cache.set(cle_historique, historique[-HISTORIQUE_MAX:], 60 * 60 * 24 * 7)
    return repondre({"reponse": resultat["reponse"], "liens": liens})

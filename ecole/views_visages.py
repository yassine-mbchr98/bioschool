"""الدخول بالوجه: الإدارة كتزيد الصور ديال التلاميذ والأساتذة، والباب (ESP32) كيصيفط التصويرة اللي صورها التيليفون."""
import uuid

from django.contrib import messages
from django.core.exceptions import RequestDataTooBig
from django.core.files.base import ContentFile
from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import visages as moteur
from .models import Classe, Eleve, Professeur, Visage
from .outils import admin_requis
from .presence_profs import entree_prof
from .services import entree_eleve
from .views_appareil import ARABE, appareil_autorise

TAILLE_MAX = 15 * 1024 * 1024          # الصورة كيفما جات من التيليفون (قبل ما نصغروها)

# الأخطاء ديال analyser → شنو كيتصيفط للجهاز ديال الباب
CODES_PORTE = {"image": "image", "aucun": "pas_de_visage", "petit": "visage_petit",
               "plusieurs": "plusieurs_visages", "inconnu": "visage_inconnu"}


def texte_erreur(code):
    return {
        "image": gettext("هذا الملف ليس صورة."),
        "aucun": gettext("لا يظهر أي وجه في الصورة. صوّر الوجه من الأمام وفي ضوء جيد."),
        "petit": gettext("الوجه بعيد جداً في الصورة: اقترب أكثر."),
        "plusieurs": gettext("تظهر عدة وجوه في الصورة: يجب أن يظهر وجه واحد فقط."),
    }.get(code, gettext("الصورة غير صالحة."))


def texte_probleme(probleme):
    """علاش التعرف بالوجه ما خدامش (للإدارة)."""
    if probleme == "opencv":
        return gettext("مكتبة OpenCV غير مثبتة. في الحاسوب: pip install -r requirements.txt ثم أعد تشغيل الموقع.")
    return gettext("الملف %(nom)s غير موجود في المجلد modeles_visage (بجانب manage.py).") % {"nom": probleme}


def _suivant(request):
    """نرجعو للصفحة اللي كنا فيها (القسم ولا الأساتذة)."""
    suivant = request.POST.get("suivant", "")
    if url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        return suivant
    return "visages"


def _lire_photo(request):
    """الصورة اللي تصيفطات (bytes)، ولا None مع رسالة."""
    fichier = request.FILES.get("photo")
    if fichier is None:
        messages.error(request, gettext("اختر صورة أولاً."))
        return None
    if fichier.size > TAILLE_MAX:
        messages.error(request, gettext("الصورة كبيرة جداً."))
        return None
    return fichier.read()


@admin_requis
def visages(request):
    classes = list(Classe.objects.all())
    voir = request.GET.get("voir", "")
    classe = None
    if voir == "profs":
        lignes = [{"type": "prof", "personne": p, "code": p.ppr, "photos": list(p.visages.all())}
                  for p in Professeur.objects.select_related("user").prefetch_related("visages")
                  .order_by("user__last_name", "user__first_name")]
    else:
        classe = next((c for c in classes if str(c.pk) == voir), classes[0] if classes else None)
        lignes = [{"type": "eleve", "personne": e, "code": e.cne, "photos": list(e.visages.all())}
                  for e in (classe.eleve_set.prefetch_related("visages").order_by("nom", "prenom") if classe else [])]
    probleme = moteur.probleme()
    return render(request, "visages.html", {
        "classes": classes, "classe": classe, "voir": "profs" if voir == "profs" else str(getattr(classe, "pk", "")),
        "lignes": lignes, "avec_photo": sum(1 for l in lignes if l["photos"]),
        "probleme": texte_probleme(probleme) if probleme else "", "photos_max": moteur.PHOTOS_MAX,
    })


def inscrire_photo(personne, donnees):
    """كتزيد صورة الوجه لتلميذ ولا أستاذ (الموقع ولا الباب). كترجع dict:
    ok=False مع erreur (trop، image، aucun، petit، plusieurs، doublon + autre)،
    ولا ok=True مع differente (ما كتشبهش للصور القدام ديالو) و ressemble (شخص آخر كيشبه ليه)."""
    if personne.visages.count() >= moteur.PHOTOS_MAX:
        return {"ok": False, "erreur": "trop"}
    a = moteur.analyser(donnees)
    if a["erreur"]:
        return {"ok": False, "erreur": a["erreur"]}
    # نفس الوجه مسجل باسم شخص آخر؟ (غلط فالسمية، ولا نفس الشخص جوج مرات)
    cle = ("prof", personne.pk) if isinstance(personne, Professeur) else ("eleve", personne.pk)
    autre, score_autre, _ = moteur.comparer(a["vecteur"], sauf=cle)
    if autre and score_autre >= moteur.DOUBLON:
        return {"ok": False, "erreur": "doublon", "autre": moteur.personne(autre)}
    meme = moteur.ressemblance(a["vecteur"], personne.visages.all())     # واش كيشبه للصور القدام ديالو؟

    v = Visage(vecteur=a["vecteur"].tobytes(), **{cle[0]: personne})
    v.photo.save(f"{uuid.uuid4().hex}.jpg", ContentFile(a["miniature"]), save=False)
    v.save()
    return {"ok": True, "visage": v, "differente": meme is not None and meme < moteur.SEUIL,
            "ressemble": moteur.personne(autre) if autre and score_autre >= moteur.SEUIL else None}


# niveau → كيفاش كتبان الرسالة فالموقع
NIVEAUX = {"succes": messages.success, "avertissement": messages.warning, "erreur": messages.error}


def message_inscription(personne, r):
    """(niveau، الرسالة) ديال النتيجة ديال inscrire_photo. الموقع والتطبيق كيبينو نفس الرسالة."""
    if not r["ok"] and r["erreur"] == "doublon":
        return "erreur", gettext("لم تتم الإضافة: هذا الوجه مسجل من قبل باسم %(nom)s.") % {"nom": r["autre"]}
    if not r["ok"] and r["erreur"] == "trop":
        return "erreur", (gettext("%(nom)s: %(n)s صور على الأكثر. احذف صورة قبل إضافة أخرى.")
                          % {"nom": personne, "n": moteur.PHOTOS_MAX})
    if not r["ok"]:
        return "erreur", f"{personne}: {texte_erreur(r['erreur'])}"
    if r["differente"]:
        return "avertissement", (gettext("تمت إضافة الصورة، ولكنها لا تشبه الصور الأخرى لـ %(nom)s: "
                                         "تأكد أنها نفس الشخص.") % {"nom": personne})
    if r["ressemble"]:
        return "avertissement", (gettext("تمت إضافة الصورة، ولكن هذا الوجه يشبه %(autre)s: قد يخلط الجهاز بينهما.")
                                 % {"autre": r["ressemble"]})
    return "succes", gettext("تمت إضافة صورة الوجه: %(nom)s.") % {"nom": personne}


def message_test(r):
    """(niveau، الرسالة) ديال «جرّب التعرف» (reconnaitre)."""
    if r["erreur"] == "inconnu":
        return "avertissement", (gettext("لم يتم التعرف على هذا الوجه (أقرب تشابه: %(s)s%%).")
                                 % {"s": round(r["score"] * 100)})
    if r["erreur"]:
        return "erreur", texte_erreur(r["erreur"])
    p = r["personne"]
    qui = f"{p} ({p.classe})" if isinstance(p, Eleve) else f"{p} ({gettext('أستاذ(ة)')})"
    return "succes", gettext("تم التعرف على: %(nom)s. التشابه: %(s)s%%.") % {"nom": qui, "s": round(r["score"] * 100)}


@admin_requis
@require_POST
def visage_ajouter(request):
    suivant = _suivant(request)
    if request.POST.get("eleve"):
        personne = get_object_or_404(Eleve, pk=request.POST["eleve"])
    elif request.POST.get("prof"):
        personne = get_object_or_404(Professeur, pk=request.POST["prof"])
    else:
        raise Http404
    if personne.visages.count() >= moteur.PHOTOS_MAX:
        messages.error(request, gettext("%(nom)s: %(n)s صور على الأكثر. احذف صورة قبل إضافة أخرى.")
                       % {"nom": personne, "n": moteur.PHOTOS_MAX})
        return redirect(suivant)
    donnees = _lire_photo(request)
    if donnees is None:
        return redirect(suivant)
    try:
        r = inscrire_photo(personne, donnees)
    except moteur.MoteurIndisponible as e:
        messages.error(request, texte_probleme(str(e)))
        return redirect(suivant)
    niveau, texte = message_inscription(personne, r)
    NIVEAUX[niveau](request, texte)
    return redirect(suivant)


@admin_requis
@require_POST
def visage_supprimer(request, pk):
    v = get_object_or_404(Visage, pk=pk)
    nom = v.eleve or v.prof
    v.delete()
    messages.success(request, gettext("تم حذف الصورة: %(nom)s.") % {"nom": nom})
    return redirect(_suivant(request))


@admin_requis
def visage_photo(request, pk):
    """الصورة ديال الوجه: غير للإدارة."""
    v = get_object_or_404(Visage, pk=pk)
    try:
        reponse = FileResponse(v.photo.open("rb"), content_type="image/jpeg")
    except (FileNotFoundError, ValueError):
        raise Http404
    reponse["Cache-Control"] = "private, max-age=3600"
    return reponse


@admin_requis
@require_POST
def visage_tester(request):
    """تجربة: شكون هادا؟ (بلا ما يتسجل الحضور)."""
    suivant = _suivant(request)
    donnees = _lire_photo(request)
    if donnees is None:
        return redirect(suivant)
    try:
        r = moteur.reconnaitre(donnees)
    except moteur.MoteurIndisponible as e:
        messages.error(request, texte_probleme(str(e)))
        return redirect(suivant)
    niveau, texte = message_test(r)
    NIVEAUX[niveau](request, texte)
    return redirect(suivant)


@csrf_exempt          # الجهاز ما عندوش CSRF: كيتعرف بالساروت X-Device-Key
@require_POST
def visage_appareil(request):
    """الباب: التيليفون صور الوجه، و ESP32 صيفط التصويرة (image/jpeg). الجواب بحال api/pointages (نفس القواعد)."""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    try:
        donnees = request.body
    except RequestDataTooBig:
        donnees = b""
    if not donnees:
        return JsonResponse({"ok": False, "erreur": "image", "action": "refuse"}, status=400)
    try:
        r = moteur.reconnaitre(donnees)
    except moteur.MoteurIndisponible as e:
        return JsonResponse({"ok": False, "erreur": "moteur", "detail": str(e), "action": "refuse"}, status=503)
    if r["erreur"]:
        return JsonResponse({"ok": False, "erreur": CODES_PORTE[r["erreur"]], "action": "refuse",
                             "score": r.get("score", 0)}, status=400 if r["erreur"] == "image" else 404)

    p = r["personne"]
    if isinstance(p, Professeur):                    # الأستاذ: الباب كيتحل ليه ديما، والحضور ديالو كيتسجل
        entree_prof(p)
        return JsonResponse({"ok": True, "type": "prof", "action": "ouvrir", "nom": str(p), "score": r["score"]},
                            json_dumps_params=ARABE)
    resultat = entree_eleve(p)                       # نفس القواعد ديال البصمة: فالوقت، متأخر، ممنوع
    demande = resultat.get("demande")
    return JsonResponse({
        "ok": True,
        "type": "eleve",
        "action": resultat["action"],
        "eleve": str(p),
        "classe": p.classe.nom,
        "demande": demande.pk if demande else None,
        "minutes_retard": demande.minutes_retard if demande else 0,
        "absences": demande.nb_absences if demande else 0,
        "deja": resultat.get("deja", False),
        "raison": resultat.get("raison", ""),          # v8: action "prof": prof_absent ولا pas_de_seance
        "debut": resultat["seance"].debut.strftime("%H:%M") if resultat.get("seance") else "",
        "score": r["score"],
    }, status=201 if resultat.get("nouveau") else 200, json_dumps_params=ARABE)


# ------------------------------------------------------------------ تسجيل الوجه من الباب، بحال البصمة
# فـ Serial Monitor: v5 ← التيليفون ديال الباب كيصور، والوجه كيتسجل للشخص اللي عندو البصمة رقم 5 فالموقع.

def _par_empreinte(request):
    """التلميذ ولا الأستاذ اللي عندو رقم البصمة ?empreinte=N (الأستاذ الأول، بحال api/pointages)."""
    try:
        numero = int(request.GET.get("empreinte", ""))
    except ValueError:
        return None
    meme = Q(empreinte_id=numero) | Q(empreinte2_id=numero)                  # v10: البصمة الأولى ولا الثانية
    return (Professeur.objects.select_related("user").filter(meme).first()
            or Eleve.objects.select_related("classe").filter(meme).first())


@csrf_exempt
@require_POST
def visage_inscrire_appareil(request):
    """الباب: صورة الوجه (image/jpeg) للشخص اللي عندو رقم البصمة ?empreinte=N."""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    personne = _par_empreinte(request)
    if personne is None:
        return JsonResponse({"ok": False, "erreur": "inconnu"}, status=404)
    try:
        donnees = request.body
    except RequestDataTooBig:
        donnees = b""
    if not donnees:
        return JsonResponse({"ok": False, "erreur": "image", "nom": str(personne)}, status=400)
    try:
        r = inscrire_photo(personne, donnees)
    except moteur.MoteurIndisponible as e:
        return JsonResponse({"ok": False, "erreur": "moteur", "detail": str(e)}, status=503)
    if not r["ok"]:
        corps = {"ok": False, "erreur": CODES_PORTE.get(r["erreur"], r["erreur"]), "nom": str(personne)}
        if r["erreur"] == "doublon":
            corps["autre"] = str(r["autre"])
        statut = 409 if r["erreur"] in ("trop", "doublon") else 400 if r["erreur"] == "image" else 404
        return JsonResponse(corps, status=statut, json_dumps_params=ARABE)
    return JsonResponse({
        "ok": True,
        "type": "prof" if isinstance(personne, Professeur) else "eleve",
        "nom": str(personne),
        "photos": personne.visages.count(),
        "differente": r["differente"],
        "ressemble": str(r["ressemble"]) if r["ressemble"] else "",
    }, status=201, json_dumps_params=ARABE)


@csrf_exempt
@require_POST
def visage_supprimer_appareil(request):
    """الباب: كيمسح كل الصور ديال الوجه للشخص اللي عندو رقم البصمة ?empreinte=N (Serial Monitor: -v5)."""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    personne = _par_empreinte(request)
    if personne is None:
        return JsonResponse({"ok": False, "erreur": "inconnu"}, status=404)
    n = 0
    for v in personne.visages.all():
        v.delete()                     # كيمسح حتى الملف
        n += 1
    return JsonResponse({"ok": True, "nom": str(personne), "supprimees": n}, json_dumps_params=ARABE)

"""حسابات الدخول ديال الأساتذة وأولياء الأمور: الإدارة كتطبع لكل واحد ورقة فيها اسم المستخدم وكلمة المرور.
Django كيحفظ غير الـ hash ديال كلمة المرور (ما كتقراش)، إذن ملي الإدارة كتعطي كلمة مرور (ولا كتتصاوب بوحدها)
كنحفظوها حتى فـ Identifiant. الحسابات القدام (قبل هاد الصفحة) كلمة المرور ديالهم «غير معروفة»: كتعطيهم الإدارة
وحدة جديدة وكتطبعها. الموقع والتطبيق كيستعملو نفس الفونكسيونات."""
import secrets

from .models import Identifiant, Parent, Professeur

LETTRES = "abcdefghjkmnpqrstuvwxyz"       # بلا i و l و o: كيتخلطو مع 1 و 0 فالورقة
CHIFFRES = "23456789"                      # بلا 0 و 1
GENRES = ("prof", "parent")


def nouveau_mot_de_passe():
    """كلمة مرور ساهلة فالكتابة فالتيليفون: 4 حروف صغار + 4 أرقام (مثلاً kafu4827)."""
    return ("".join(secrets.choice(LETTRES) for _ in range(4))
            + "".join(secrets.choice(CHIFFRES) for _ in range(4)))


def definir(user, mot_de_passe=None):
    """كيعطي للحساب كلمة المرور (ولا وحدة جديدة إلا كانت خاوية) وكيحفظها للطباعة. كترجع كلمة المرور."""
    mot_de_passe = mot_de_passe or nouveau_mot_de_passe()
    user.set_password(mot_de_passe)
    user.save()
    Identifiant.objects.update_or_create(user=user, defaults={"mot_de_passe": mot_de_passe,
                                                              "empreinte": user.password, "personnel": False})
    return mot_de_passe


def choisi_par_utilisateur(user):
    """مول الحساب (أستاذ ولا ولي أمر) بدل كلمة المرور بنفسو: ما كتتحفظش (الورقة القديمة ما بقاتش صالحة)،
    و«كلمات مرور للحسابات الناقصة» ما كتقيسوش. الإدارة تقدر تعطيه وحدة جديدة إلا نساها."""
    if user.is_staff:
        return
    Identifiant.objects.update_or_create(user=user, defaults={"mot_de_passe": "", "empreinte": user.password,
                                                              "personnel": True})


def personnel(user):
    """واش مول الحساب هو اللي اختار كلمة المرور ديالو؟"""
    try:
        return user.identifiant.personnel
    except Identifiant.DoesNotExist:
        return False


def connu(user):
    """كلمة المرور المحفوظة إلا مازال هي ديال الحساب، ولا None (ما تحفظاتش، ولا تبدلات من /admin/)."""
    try:
        i = user.identifiant
    except Identifiant.DoesNotExist:
        return None
    if not i.mot_de_passe:
        return None
    if i.empreinte == user.password:
        return i.mot_de_passe
    if user.check_password(i.mot_de_passe):          # نفس الكلمة، ولكن Django عاود حسب الـ hash
        Identifiant.objects.filter(pk=i.pk).update(empreinte=user.password)
        return i.mot_de_passe
    return None


def personne(genre, pk):
    """الأستاذ ولا ولي الأمر (genre: prof / parent)، ولا None."""
    modele = Professeur if genre == "prof" else Parent if genre == "parent" else None
    if modele is None:
        return None
    return modele.objects.select_related("user").filter(pk=pk).first()


def personnes(voir, classe=None, ids=None):
    """الأساتذة (voir="profs") ولا أولياء الأمور (كاملين، ولا ديال تلاميذ قسم). ids: غير هادو.
    كل واحد: dict فيه كلشي اللي خاص الصفحة، التطبيق والورقة. mot_de_passe = None إلا ما معروفاش،
    و personnel = True إلا مول الحساب هو اللي اختارها."""
    if voir == "profs":
        qs = Professeur.objects.select_related("user__identifiant").order_by("user__last_name", "user__first_name")
    else:
        qs = (Parent.objects.select_related("user__identifiant").prefetch_related("enfants__classe")
              .order_by("user__last_name", "user__first_name"))
        if classe:
            qs = qs.filter(enfants__classe=classe).distinct()
    if ids is not None:
        qs = qs.filter(pk__in=ids)
    liste = []
    for p in qs:
        u = p.user
        d = {"genre": "prof" if voir == "profs" else "parent", "id": p.pk, "user_id": u.pk,
             "nom": (f"{u.first_name} {u.last_name}".strip() or u.username), "username": u.username,
             "mot_de_passe": connu(u), "personnel": personnel(u), "actif": u.is_active}
        if voir == "profs":
            d["ppr"] = p.ppr
        else:
            d["telephone"] = p.telephone
            d["enfants"] = [{"nom": str(e), "classe": e.classe.nom} for e in p.enfants.all()]
        liste.append(d)
    return liste


def donner_manquants(voir, classe=None):
    """كلمة مرور جديدة لكل حساب (فهاد الاختيار) اللي كلمة المرور ديالو ما معروفاش. كترجع شحال.
    اللي اختارو كلمة المرور بنفسهم ما كيتقاسوش."""
    n = 0
    for d in personnes(voir, classe):
        if d["mot_de_passe"] is None and not d["personnel"]:
            p = personne(d["genre"], d["id"])
            definir(p.user)
            n += 1
    return n


def lire_ids(texte):
    """"3,7,12" → [3, 7, 12]، ولا None (الكل)."""
    ids = [int(x) for x in str(texte or "").split(",") if x.strip().isdigit()]
    return ids or None

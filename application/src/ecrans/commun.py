"""الحوايج المشتركة بين الشاشات: الألوان، الشريط، البطاقات، الرسائل، الفورمات، الملفات، والتنقل."""
from datetime import date, datetime, time

import flet as ft

import api

BLEU_NUIT = "#031740"
BLEU = "#1C74DB"
OR = "#E3A33A"
VERT, ORANGE, ROUGE, GRIS = ft.Colors.GREEN_700, ft.Colors.AMBER_800, ft.Colors.RED_700, ft.Colors.GREY_600
STATUTS = {
    "en_attente": ("في الانتظار", ORANGE),
    "accepte": ("مقبول", VERT),
    "refuse": ("مرفوض", ROUGE),
}
ETATS_JOUR = {                     # الحالة ديال التلميذ اليوم (بحال الموقع)
    "present": ("دخل اليوم", VERT),
    "retard": ("دخل متأخراً", ORANGE),
    "pas_encore": ("لم يدخل بعد", ROUGE),
    "absent": ("لم يدخل", ROUGE),
    "sans_cours": ("لا حصة اليوم", GRIS),
}


# ---------------------------------------------------------------- قطع صغيرة
def barre(titre, actions, retour=None, menu=None):
    """الشريط اللي فالفوق، بلون BioSchool ID. retour: زر الرجوع. menu: زر القائمة (الإدارة)."""
    bouton = None
    if retour:
        bouton = ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=ft.Colors.WHITE, on_click=lambda e: retour())
    elif menu:
        bouton = ft.IconButton(icon=ft.Icons.MENU, icon_color=ft.Colors.WHITE, on_click=menu)
    return ft.AppBar(title=ft.Text(titre, weight=ft.FontWeight.BOLD), bgcolor=BLEU_NUIT,
                     color=ft.Colors.WHITE, actions=actions, leading=bouton, automatically_imply_leading=False)


def ltr(texte):
    """كيخلي الأرقام والساعات من اليسار لليمين (13.9% ماشي %13.9، و 08:00–10:00)."""
    return "⁦" + str(texte) + "⁩"


def pastille(texte, couleur):
    """كتابة صغيرة بيضا على لون."""
    return ft.Container(content=ft.Text(texte, color=ft.Colors.WHITE, size=13), bgcolor=couleur,
                        border_radius=12, padding=ft.Padding.symmetric(horizontal=10, vertical=4))


def etiquette(texte, couleur):
    """كتابة ملونة على خلفية فاتحة (بحال «etiquette» فالموقع)."""
    return ft.Container(content=ft.Text(texte, color=couleur, size=13, weight=ft.FontWeight.W_600),
                        bgcolor=ft.Colors.with_opacity(0.12, couleur), border_radius=12,
                        padding=ft.Padding.symmetric(horizontal=10, vertical=4))


def vide(texte, icone=ft.Icons.INBOX):
    """ما كاين والو."""
    return ft.Container(content=ft.Column([ft.Icon(icon=icone, size=40, color=ft.Colors.GREY_400),
                                           ft.Text(texte, color=ft.Colors.GREY_700, text_align=ft.TextAlign.CENTER)],
                                          horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6),
                        padding=24, alignment=ft.Alignment.CENTER)


def titre(texte, icone=None, action=None):
    """عنوان ديال بطاقة، مع زر صغير على الجنب (اختياري)."""
    ligne = [ft.Icon(icon=icone, color=BLEU, size=20)] if icone else []
    ligne.append(ft.Text(texte, size=16, weight=ft.FontWeight.BOLD, expand=True))
    if action:
        ligne.append(action)
    return ft.Row(ligne, spacing=8)


def carte(*controles, on_click=None, padding=14, couleur=None):
    """بطاقة فيها سطور (Column)."""
    return ft.Card(content=ft.Container(content=ft.Column(list(controles), spacing=8), padding=padding,
                                        ink=on_click is not None, on_click=on_click), bgcolor=couleur)


def info(icone, texte, couleur=None, gras=False):
    """سطر: أيقونة + كتابة."""
    return ft.Row([ft.Icon(icon=icone, size=18, color=couleur or ft.Colors.GREY_700),
                   ft.Text(texte, expand=True, color=couleur, weight=ft.FontWeight.BOLD if gras else None)],
                  spacing=8)


def kpi(valeur, label, icone, couleur):
    """مربع فيه رقم كبير (لوحة التحكم)."""
    return ft.Container(
        content=ft.Row([
            ft.Container(content=ft.Icon(icon=icone, color=ft.Colors.WHITE, size=22), bgcolor=couleur,
                         border_radius=12, width=42, height=42, alignment=ft.Alignment.CENTER),
            ft.Column([ft.Text(str(valeur), size=22, weight=ft.FontWeight.BOLD),
                       ft.Text(label, size=12, color=ft.Colors.GREY_700, max_lines=2)], spacing=0, expand=True),
        ], spacing=10),
        bgcolor=ft.Colors.WHITE, border_radius=14, padding=12, col={"xs": 6, "md": 3},
        border=ft.Border.all(1, ft.Colors.GREY_200))


def barre_taux(nom, taux):
    """سطر ديال المبيان: القسم، الشريط، والنسبة."""
    return ft.Row([
        ft.Text(nom, width=70, size=13),
        ft.Container(content=ft.ProgressBar(value=min(taux / 100, 1), color=ft.Colors.RED_400, bgcolor=ft.Colors.GREY_200,
                                            bar_height=10, border_radius=5), expand=True),
        ft.Text(ltr(f"{taux}%"), width=52, size=13, text_align=ft.TextAlign.END),
    ], spacing=8)


def resume_classe(c):
    """الأرقام ديال قسم: اليوم، شكون غاب فآخر حصة، والغياب ديال آخر 30 يوم (بحال بطاقة القسم فالموقع)."""
    j, m = c["aujourdhui"], c["mois"]
    if j["cours"]:
        aujourdhui = ft.Row([pastille(f"الحاضرون: {j['presents']}", VERT),
                             pastille(f"الغائبون: {j['absents']}", ROUGE),
                             pastille(f"المتأخرون: {j['retards']}", ORANGE)], spacing=6, wrap=True, run_spacing=6)
    else:
        aujourdhui = ft.Text("لا توجد حصص لهذا القسم اليوم.", color=ft.Colors.GREY_700)
    lignes = [aujourdhui]
    veille = c.get("veille") or {}
    if veille.get("date"):
        noms = veille.get("absents") or []
        lignes.append(ft.Text(f"غابوا في آخر حصة ({veille.get('texte') or date_lisible(veille['date'])}): "
                              + ("، ".join(noms) if noms else "لا أحد"), size=13, color=ft.Colors.GREY_800))
    lignes += [
        ft.Text(f"نسبة الغياب (آخر 30 يوماً): {ltr(str(m['taux']) + '%')}", weight=ft.FontWeight.BOLD),
        ft.ProgressBar(value=min(m["taux"] / 100, 1), color=ft.Colors.RED_400, bgcolor=ft.Colors.GREY_200,
                       bar_height=8, border_radius=4),
        ft.Text(f"أيام الدراسة: {m['jours']}، مجموع ساعات الغياب: {m['absences']}", size=13, color=ft.Colors.GREY_700),
    ]
    return lignes


def cartes_vacances(liste):
    """«العطل المدرسية» (الأستاذ وولي الأمر)، بحال الموقع. [] إلا ما كاين حتى عطلة جاية."""
    if not liste:
        return []
    lignes = [ft.Row([ft.Icon(icon=ft.Icons.BEACH_ACCESS, color=VERT if v["en_cours"] else BLEU, size=20),
                      ft.Column([ft.Text(v["titre"], weight=ft.FontWeight.BOLD),
                                 ft.Text(f"من {v['debut']} إلى {v['fin']}", size=13, color=ft.Colors.GREY_700)],
                                spacing=0, expand=True),
                      *([etiquette("جارية", VERT)] if v["en_cours"] else [])]) for v in liste]
    return [carte(titre("العطل المدرسية", ft.Icons.BEACH_ACCESS), *lignes)]


def avatar(nom, couleur=BLEU):
    return ft.CircleAvatar(content=ft.Text((nom or "?")[:1], color=ft.Colors.WHITE), bgcolor=couleur, radius=18)


def carte_demande(d, boutons=None):
    """بطاقة ديال طلب فالباب (تأخر ولا منع). boutons: أزرار القبول والرفض (للإدارة)."""
    ligne_heure = (f"وصل {ltr(d['heure'])}، ممنوع: {d['nb_absences']} ساعات غياب" if d.get("type") == "absences"
                   else f"وصل {ltr(d['heure'])}، متأخر {d['minutes_retard']} دقيقة")
    lignes = [
        ft.Row([ft.Text(d["eleve"], size=17, weight=ft.FontWeight.BOLD, expand=True),
                ft.Text(d["classe"], color=ft.Colors.GREY_700)]),
        ft.Row([ft.Icon(icon=ft.Icons.BLOCK if d.get("type") == "absences" else ft.Icons.ACCESS_TIME, size=18,
                        color=ROUGE if d.get("type") == "absences" else ft.Colors.GREY_700),
                ft.Text(ligne_heure, expand=True)]),
    ]
    if boutons:
        lignes.append(ft.Row(boutons, spacing=10))
    else:
        texte, couleur = STATUTS[d["statut"]]
        if d.get("traite_par"):
            texte += f" ({d['traite_par']})"
        lignes.append(ft.Row([pastille(texte, couleur)]))
    return ft.Card(content=ft.Container(content=ft.Column(lignes, spacing=8), padding=14))


def boutons_decision(accepter, refuser, texte_oui="قبول", texte_non="رفض"):
    """زر القبول (أخضر) وزر الرفض."""
    return [
        ft.FilledButton(content=texte_oui, icon=ft.Icons.CHECK, style=ft.ButtonStyle(bgcolor=VERT),
                        on_click=lambda e: accepter()),
        ft.OutlinedButton(content=texte_non, icon=ft.Icons.CLOSE, style=ft.ButtonStyle(color=ROUGE),
                          on_click=lambda e: refuser()),
    ]


def date_iso(valeur):
    """datetime / date → "2026-12-03"."""
    if isinstance(valeur, datetime):
        valeur = valeur.date()
    return valeur.isoformat() if isinstance(valeur, date) else ""


def date_lisible(iso):
    """"2026-12-03" → "03/12/2026"."""
    try:
        return date.fromisoformat(iso).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return ""


# ---------------------------------------------------------------- الفضاء (الحساب المفتوح)
class Espace:
    """الفضاء ديال حساب (الإدارة، الأستاذ، ولي الأمر): التوكن، الرسائل، والشاشات."""

    def __init__(self, page: ft.Page, compte):
        self.page, self.compte, self.token = page, compte, compte["token"]
        self.actif = True               # كيولي False ملي كنخرجو (باش يحبس الشيك ديال الجديد)
        self.menu = None                # الإدارة: الفونكسيون اللي كتحل القائمة
        self.recharger = lambda: None   # زر التحديث: كيعاود يحل الشاشة اللي فيها
        self.sous_ecran = False         # True فشاشة داخلية (فورم، تفاصيل): ما نبدلوهاش بوحدنا

    def boutons(self, *autres):
        """الأزرار ديال الشريط: (أزرار خاصة) + التحديث + الحساب (تغيير كلمة المرور، الخروج)."""
        return [*autres,
                ft.IconButton(icon=ft.Icons.REFRESH, icon_color=ft.Colors.WHITE, tooltip="تحديث",
                              on_click=lambda e: self.recharger()),
                ft.PopupMenuButton(icon=ft.Icons.ACCOUNT_CIRCLE, icon_color=ft.Colors.WHITE, tooltip="الحساب", items=[
                    ft.PopupMenuItem(content=ft.Text(self.compte.get("nom", ""), weight=ft.FontWeight.BOLD),
                                     icon=ft.Icons.PERSON),
                    ft.PopupMenuItem(content="تغيير كلمة المرور", icon=ft.Icons.LOCK_RESET,
                                     on_click=lambda e: self.changer_mot_de_passe()),
                    ft.PopupMenuItem(content="خروج", icon=ft.Icons.LOGOUT, on_click=lambda e: self.quitter())])]

    def changer_mot_de_passe(self):
        from ecrans.compte import changer_mot_de_passe          # هنا باش ما يتداخلوش الملفات
        changer_mot_de_passe(self)

    def message(self, texte, couleur=BLEU_NUIT, duree=4000):
        self.page.show_dialog(ft.SnackBar(content=ft.Text(texte, color=ft.Colors.WHITE), bgcolor=couleur,
                                          duration=duree))

    def succes(self, texte):
        self.message(texte, VERT)

    def erreur(self, erreur):
        if isinstance(erreur, api.ErreurApi) and erreur.expire:
            self.quitter(str(erreur))
        else:
            self.message(str(erreur), ROUGE, 6000)

    def appel(self, fonction, *args, **kwargs):
        """كيعيط للـ API بالتوكن: النتيجة، ولا None مع رسالة الخطأ (التوكن سالا: الرجوع للدخول)."""
        try:
            return fonction(self.token, *args, **kwargs)
        except api.ErreurApi as e:
            self.erreur(e)
            return None

    def quitter(self, texte=None):
        """الخروج: كيتمسح الدخول المحفوظ وكنرجعو لشاشة الدخول."""
        self.actif = False
        from ecrans import session
        session.deconnexion(self.page, texte)

    def afficher(self, titre_ecran, controles, retour=None, actions=None, fab=None, defiler=True):
        """كيبدل الشاشة. defiler: كلشي فلائحة كتدور (ListView)."""
        if not self.actif:              # خرجنا (مثلاً التوكن سالا): شاشة الدخول هي اللي كتبقى
            return
        page = self.page
        self.sous_ecran = retour is not None
        page.appbar = barre(titre_ecran, actions or [], retour=retour, menu=None if retour else self.menu)
        page.floating_action_button = fab
        page.clean()
        if defiler:
            page.add(ft.ListView(controls=controles, expand=True, spacing=10,
                                 padding=ft.Padding.only(left=14, right=14, top=12, bottom=90)))
        else:
            page.add(*controles)
        page.update()

    def confirmer(self, titre_dialogue, texte, action, bouton="تأكيد", couleur=ROUGE):
        """سؤال قبل حاجة ما كترجعش (الحذف، رمز جديد...)."""
        def oui(e):
            self.page.pop_dialog()
            action()

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(titre_dialogue), content=ft.Text(texte),
            actions=[ft.TextButton(content="إلغاء", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton(content=bouton, style=ft.ButtonStyle(bgcolor=couleur), on_click=oui)]))

    def demander_texte(self, titre_dialogue, label, action, bouton="تأكيد", couleur=BLEU):
        """نافذة فيها خانة وحدة (مثلاً ملاحظة الإدارة). action(texte)."""
        champ = ft.TextField(label=label, multiline=True, min_lines=1, max_lines=3, max_length=200)

        def valider(e):
            self.page.pop_dialog()
            action(champ.value.strip())

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(titre_dialogue), content=champ,
            actions=[ft.TextButton(content="إلغاء", on_click=lambda e: self.page.pop_dialog()),
                     ft.FilledButton(content=bouton, style=ft.ButtonStyle(bgcolor=couleur), on_click=valider)]))


def choisir_date(page, valeur_iso, action, premier=date(2020, 1, 1), dernier=date(2035, 12, 31)):
    """الكاليندريي. action(date)."""
    try:
        valeur = date.fromisoformat(valeur_iso) if valeur_iso else date.today()
    except ValueError:
        valeur = date.today()

    def change(e):
        if e.control.value:
            v = e.control.value
            action(v.date() if isinstance(v, datetime) else v)

    page.show_dialog(ft.DatePicker(value=valeur, first_date=premier, last_date=dernier, on_change=change))


def choisir_heure(page, valeur, action):
    """الساعة (08:00). action("08:00")."""
    try:
        h, m = (int(x) for x in (valeur or "08:00").split(":")[:2])
        depart = time(h, m)
    except ValueError:
        depart = time(8, 0)

    def change(e):
        if e.control.value:
            action(e.control.value.strftime("%H:%M"))

    page.show_dialog(ft.TimePicker(value=depart, on_change=change, hour_format=ft.TimePickerHourFormat.H24))


# ---------------------------------------------------------------- الملفات والروابط
_SERVICES = {}


def _service(page, classe):
    """FilePicker و UrlLauncher: واحد لكل صفحة."""
    cle = (id(page), classe.__name__)
    if cle not in _SERVICES:
        _SERVICES[cle] = classe()
    return _SERVICES[cle]


async def choisir_fichier(page, images=False, extensions=None):
    """كيحل الاختيار ديال ملف فالتيليفون. كترجع (السمية، bytes) ولا None إلا ما اختار والو."""
    if images:
        genre = ft.FilePickerFileType.IMAGE
    elif extensions:
        genre = ft.FilePickerFileType.CUSTOM
    else:
        genre = ft.FilePickerFileType.ANY
    fichiers = await _service(page, ft.FilePicker).pick_files(
        file_type=genre, allowed_extensions=extensions if genre == ft.FilePickerFileType.CUSTOM else None,
        with_data=True, compression_quality=85 if images else 0)
    if not fichiers:
        return None
    f = fichiers[0]
    contenu = f.bytes
    if contenu is None and f.path:              # الحاسوب: كنقراو الملف من البلاصة ديالو
        with open(f.path, "rb") as fichier:
            contenu = fichier.read()
    return (f.name, contenu) if contenu else None


async def ouvrir_lien(page, chemin):
    """كيحل رابط فالمتصفح ديال التيليفون (ملف، Excel، صفحة الكاميرا)."""
    await _service(page, ft.UrlLauncher).launch_url(api.adresse(chemin), mode=ft.LaunchMode.EXTERNAL_APPLICATION)


# ---------------------------------------------------------------- الفورمات
class Formulaire:
    """فورم بسيط: كل خانة عندها نفس السمية ديال الموقع، والأخطاء ديال Django كيبانو تحت كل خانة."""

    def __init__(self, page):
        self.page = page
        self.champs = {}                   # السمية → (الخانة، كيفاش نقراو القيمة، كيفاش نبينو الخطأ)
        self.general = ft.Text(color=ROUGE, visible=False)

    def _ajouter(self, nom, champ, lire, montrer=None):
        if montrer is None:                # TextField: error، Dropdown: error_text
            attribut = "error_text" if isinstance(champ, ft.Dropdown) else "error"
            montrer = lambda texte: setattr(champ, attribut, texte)      # noqa: E731
        self.champs[nom] = (champ, lire, montrer)
        return champ

    def texte(self, nom, label, valeur="", **options):
        return self._ajouter(nom, ft.TextField(label=label, value=valeur or "", **options), lambda c: c.value.strip())

    def mot_de_passe(self, nom, label, aide=None):
        return self._ajouter(nom, ft.TextField(label=label, password=True, can_reveal_password=True, helper=aide),
                             lambda c: c.value)

    def nombre(self, nom, label, valeur=None, aide=None):
        champ = ft.TextField(label=label, value="" if valeur in (None, "") else str(valeur), helper=aide,
                             keyboard_type=ft.KeyboardType.NUMBER, input_filter=ft.NumbersOnlyInputFilter())
        return self._ajouter(nom, champ, lambda c: int(c.value) if c.value.strip().isdigit() else None)

    def choix(self, nom, label, options, valeur=None):
        """options: [(key, texte)]."""
        champ = ft.Dropdown(label=label, value=None if valeur in (None, "") else str(valeur), expand=True,
                            options=[ft.DropdownOption(key=str(k), text=t) for k, t in options])
        return self._ajouter(nom, champ, lambda c: c.value or "")

    def date(self, nom, label, valeur_iso=""):
        """التاريخ: كيبان 14/05/2013، وكيتصيفط 2013-05-14."""
        champ = ft.TextField(label=label, value=date_lisible(valeur_iso), read_only=True, data=valeur_iso or "")

        def choisi(d):
            champ.data, champ.value = d.isoformat(), d.strftime("%d/%m/%Y")
            champ.error = None
            self.page.update()

        def effacer(e):
            champ.data, champ.value = "", ""
            self.page.update()

        champ.on_click = lambda e: choisir_date(self.page, champ.data, choisi)
        champ.suffix = ft.Row([ft.IconButton(icon=ft.Icons.CALENDAR_TODAY, on_click=lambda e: choisir_date(
            self.page, champ.data, choisi)), ft.IconButton(icon=ft.Icons.CLOSE, on_click=effacer)], tight=True, spacing=0)
        return self._ajouter(nom, champ, lambda c: c.data or "")

    def heure(self, nom, label, valeur=""):
        champ = ft.TextField(label=label, value=valeur, hint_text="08:00", keyboard_type=ft.KeyboardType.DATETIME)

        def choisie(h):
            champ.value, champ.error = h, None
            self.page.update()

        champ.suffix = ft.IconButton(icon=ft.Icons.SCHEDULE, on_click=lambda e: choisir_heure(self.page, champ.value,
                                                                                             choisie))
        return self._ajouter(nom, champ, lambda c: c.value.strip())

    def special(self, nom, controle, lire, montrer):
        """خانة خاصة (مثلاً اختيار الأبناء): lire(controle) → القيمة، montrer(texte) → الخطأ."""
        return self._ajouter(nom, controle, lire, montrer)

    def valeurs(self):
        return {nom: lire(champ) for nom, (champ, lire, _m) in self.champs.items()}

    def montrer_erreurs(self, erreur):
        """الأخطاء ديال Django: كل خانة والخطأ ديالها، والباقي فوق."""
        self.effacer_erreurs()
        reste = []
        for nom, messages in (erreur.erreurs or {}).items():
            if nom in self.champs:
                self.champs[nom][2](" ".join(messages))
            else:
                reste += messages
        if reste or not erreur.erreurs:
            self.general.value, self.general.visible = " ".join(reste) or str(erreur), True
        self.page.update()

    def effacer_erreurs(self):
        for _champ, _lire, montrer in self.champs.values():
            montrer(None)
        self.general.visible = False

    def envoyer(self, espace, fonction, apres, *args):
        """كيصيفط الفورم: fonction(token, valeurs, *args). مزيان: apres(النتيجة). غالط: الأخطاء تحت الخانات."""
        try:
            resultat = fonction(espace.token, self.valeurs(), *args)
        except api.ErreurApi as e:
            if e.expire:
                espace.erreur(e)
            else:
                self.montrer_erreurs(e)
            return
        apres(resultat)

    def controles(self, bouton):
        """الخانات واحدة تحت الأخرى، والزر الأخير."""
        return [ft.Column([self.general, *[c for c, _l, _m in self.champs.values()], bouton], spacing=14,
                          horizontal_alignment=ft.CrossAxisAlignment.STRETCH)]

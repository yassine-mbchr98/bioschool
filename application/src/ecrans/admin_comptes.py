"""الإدارة: حسابات الدخول ديال الأساتذة وأولياء الأمور (اسم المستخدم وكلمة المرور)، وطباعة ورقة لكل واحد.
الطباعة: التطبيق كياخد رابط مؤقت (15 دقيقة) من الموقع، والمتصفح ديال التيليفون كيحل الأوراق وكيطبعها
(ولا «حفظ PDF» باش تصيفطيها للطباعة)."""
import flet as ft

import api
from ecrans.commun import BLEU, OR, ORANGE, ROUGE, VERT, avatar, carte, etiquette, info, ltr, ouvrir_lien, vide

CACHE = "••••••••"


def _texte_mdp(mdp, visible):
    return ft.Text(ltr(mdp if visible else CACHE), size=17, weight=ft.FontWeight.BOLD, selectable=visible,
                   style=ft.TextStyle(font_family="monospace", letter_spacing=2))


async def imprimer(e, voir, classe=None, ids=None):
    """كيحل أوراق الدخول فالمتصفح (الطباعة كتبدا بوحدها)."""
    lien = e.appel(api.lien_impression, voir, classe, ids)
    if lien:
        await ouvrir_lien(e.page, lien)


def montrer_compte(e, r, titre_dialogue="تم إنشاء الحساب"):
    """بعد ما تزاد حساب (ولا كلمة مرور جديدة): اسم المستخدم وكلمة المرور، وزر طباعة الورقة ديالو."""
    async def ouvrir(ev):
        e.page.pop_dialog()
        await ouvrir_lien(e.page, r["impression"])

    e.page.show_dialog(ft.AlertDialog(
        title=ft.Text(titre_dialogue),
        content=ft.Column([
            ft.Text("اسم المستخدم", color=ft.Colors.GREY_700, size=13),
            ft.Text(ltr(r["username"]), size=18, weight=ft.FontWeight.BOLD, selectable=True),
            ft.Text("كلمة المرور", color=ft.Colors.GREY_700, size=13),
            ft.Text(ltr(r["mot_de_passe"]), size=22, weight=ft.FontWeight.BOLD, selectable=True,
                    style=ft.TextStyle(font_family="monospace", letter_spacing=3)),
            ft.Text("اطبع الورقة وسلّمها له يداً بيد.", size=13),
        ], tight=True, spacing=4),
        actions=[ft.TextButton(content="حسناً", on_click=lambda ev: e.page.pop_dialog()),
                 ft.FilledButton(content="طباعة الورقة", icon=ft.Icons.PRINT, on_click=ouvrir)]))


def identifiants(e, voir="parents", classe=None):
    r = e.appel(api.identifiants, voir, classe)
    if r is None:
        e.afficher("حسابات الدخول", [vide("تعذر تحميل الحسابات.")], actions=e.boutons())
        return
    voir, classe = r["voir"], r["classe"]
    valeur = "profs" if voir == "profs" else (f"c{classe}" if classe else "parents")
    options = [ft.DropdownOption(key="profs", text="الأساتذة"),
               ft.DropdownOption(key="parents", text="أولياء الأمور: كل الأقسام"),
               *[ft.DropdownOption(key=f"c{c['id']}", text=f"أولياء الأمور: {c['nom']}") for c in r["classes"]]]

    def changer(ev):
        v = ev.control.value
        if v.startswith("c"):
            e.aller("identifiants", voir="parents", classe=v[1:])
        else:
            e.aller("identifiants", voir=v)

    choix = ft.Dropdown(label="الحسابات", value=valeur, dense=True, options=options, on_select=changer, expand=True)

    async def tout_imprimer(ev):
        await imprimer(e, voir, classe)

    def donner_manquants(ev):
        def oui():
            res = e.appel(api.nouveaux_identifiants, voir, classe)
            if res:
                e.succes(res["message"])
                e.recharger()

        e.confirmer("كلمات مرور جديدة",
                    f"إنشاء كلمة مرور جديدة لـ {r['nb_inconnus']} حساب كلمة مرورهم غير معروفة؟ "
                    "كلمات المرور القديمة لهذه الحسابات لن تعمل.", oui, "إنشاء", BLEU)

    def nouveau(d):
        def oui():
            res = e.appel(api.nouveau_identifiant, d["genre"], d["id"])
            if res:
                e.recharger()
                montrer_compte(e, res, f"كلمة مرور جديدة: {d['nom']}")

        e.confirmer("كلمة مرور جديدة", f"إعطاء كلمة مرور جديدة لـ {d['nom']}؟ كلمة المرور القديمة لن تعمل.", oui,
                    "كلمة مرور جديدة", BLEU)

    def ligne(d):
        mdp = d["mot_de_passe"]
        if mdp:
            texte = _texte_mdp(mdp, False)

            def basculer(ev, texte=texte, mdp=mdp):
                visible = ev.control.icon == ft.Icons.VISIBILITY
                ev.control.icon = ft.Icons.VISIBILITY_OFF if visible else ft.Icons.VISIBILITY
                nouveau_texte = _texte_mdp(mdp, visible)
                texte.value, texte.selectable = nouveau_texte.value, nouveau_texte.selectable
                e.page.update()

            async def une(ev, d=d):
                await imprimer(e, voir, ids=[d["id"]])

            zone_mdp = ft.Row([texte, ft.IconButton(icon=ft.Icons.VISIBILITY, tooltip="إظهار", on_click=basculer)],
                              spacing=0, tight=True)
            boutons = [ft.IconButton(icon=ft.Icons.PRINT, tooltip="طباعة الورقة", icon_color=BLEU, on_click=une)]
        elif d.get("personnel"):                 # مول الحساب بدلها بنفسو (إلا نساها: كلمة مرور جديدة)
            zone_mdp = etiquette("اختارها صاحب الحساب", VERT)
            boutons = []
        else:
            zone_mdp = etiquette("كلمة المرور غير معروفة", ORANGE)
            boutons = []
        boutons.append(ft.IconButton(icon=ft.Icons.AUTORENEW, tooltip="كلمة مرور جديدة",
                                     on_click=lambda ev, d=d: nouveau(d)))
        enfants = [etiquette(f"{x['nom']} ({x['classe']})", BLEU) for x in d.get("enfants", [])]
        return carte(
            ft.Row([avatar(d["nom"], BLEU if voir == "profs" else OR),
                    ft.Column([ft.Text(d["nom"], size=16, weight=ft.FontWeight.BOLD),
                               ft.Text(("PPR: " + d["ppr"] + " · " if voir == "profs" else "") + "اسم المستخدم: "
                                       + ltr(d["username"]), size=13, color=ft.Colors.GREY_700)], spacing=0, expand=True),
                    *boutons], spacing=6),
            ft.Row([ft.Text("كلمة المرور:", color=ft.Colors.GREY_700), zone_mdp], spacing=8, wrap=True),
            *([ft.Row(enfants, wrap=True, run_spacing=6)] if enfants else []),
            *([etiquette("حساب موقوف", ROUGE)] if not d["actif"] else []))

    actions = []
    if r["nb_connus"]:
        actions.append(ft.FilledButton(content=f"طباعة ورقة لكل واحد ({r['nb_connus']})", icon=ft.Icons.PRINT,
                                       style=ft.ButtonStyle(bgcolor=OR, color=ft.Colors.BLACK), on_click=tout_imprimer))
    if r["nb_inconnus"]:
        actions.append(ft.OutlinedButton(content=f"كلمات مرور للحسابات الناقصة ({r['nb_inconnus']})",
                                         icon=ft.Icons.LOCK_RESET, on_click=donner_manquants))
    e.afficher("حسابات الدخول", [
        ft.Row([choix]),
        ft.Row(actions, wrap=True, spacing=10, run_spacing=10) if actions else ft.Container(),
        carte(info(ft.Icons.BADGE, "يدخل كل أستاذ وكل ولي أمر إلى الموقع أو إلى التطبيق باسم المستخدم وكلمة المرور. "
                                   "اطبع ورقة لكل واحد وسلّمها له يداً بيد."),
              info(ft.Icons.HELP_OUTLINE, "«غير معروفة»: الحسابات القديمة لا تُحفظ كلمة مرورها. اضغط زر «كلمة مرور جديدة» "
                                          "(السهمان) ثم اطبع."),
              info(ft.Icons.LOCK_PERSON, "«اختارها صاحب الحساب»: غيّرها بنفسه، فلا تحتاج ورقة. إذا نسيها، أعطه "
                                         "كلمة مرور جديدة."),
              info(ft.Icons.PRINT, "الطباعة تُفتح في المتصفح: اختر الطابعة، أو «حفظ PDF» لإرسالها إلى محل الطباعة.")),
        *([ligne(d) for d in r["personnes"]] or [vide("لا يوجد أي أستاذ." if voir == "profs" else "لا يوجد أي ولي أمر.",
                                                       ft.Icons.PEOPLE)]),
    ], actions=e.boutons())

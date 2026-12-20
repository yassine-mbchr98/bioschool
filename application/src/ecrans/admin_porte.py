"""الإدارة: الدخول بلا بصمة. صور الوجه (الكاميرا ديال التيليفون ولا الألبوم، التجربة، الحذف) والرموز السرية."""
import asyncio

import flet as ft

import api
from ecrans.commun import BLEU, ORANGE, ROUGE, VERT, carte, choisir_fichier, etiquette, info, ltr, ouvrir_lien, vide

COULEURS = {"succes": VERT, "avertissement": ORANGE, "erreur": ROUGE}


# ---------------------------------------------------------------- التعرف بالوجه
def visages(e, voir=None):
    r = e.appel(api.visages, voir)
    if r is None:
        e.afficher("التعرف بالوجه", [vide("تعذر تحميل الصفحة.")], actions=e.boutons())
        return
    choix = ft.Dropdown(label="القسم", value=r["voir"] or None, dense=True,
                        options=[ft.DropdownOption(key=str(c["id"]), text=c["nom"]) for c in r["classes"]] +
                        [ft.DropdownOption(key="profs", text="الأساتذة")],
                        on_select=lambda ev: e.aller("visages", voir=ev.control.value))
    pret = not r["probleme"]

    async def tester(ev):
        f = await choisir_fichier(e.page, images=True)
        if not f:
            return
        e.message("جارٍ التعرف…")
        res = await asyncio.to_thread(e.appel, api.tester_visage, f[0], f[1])
        if res:
            e.message(res["message"], COULEURS[res["niveau"]], 8000)

    def personne(p):
        photos = [ft.Container(
            content=ft.Image(src=api.adresse(ph["url"]), width=58, height=58, fit=ft.BoxFit.COVER, border_radius=10,
                             error_content=ft.Icon(icon=ft.Icons.FACE, color=ft.Colors.GREY_400)),
            on_click=lambda ev, ph=ph: e.confirmer("حذف الصورة", f"حذف هذه الصورة لـ {p['nom']}؟",
                                                   lambda ph=ph: supprimer(ph), "حذف"),
            tooltip="حذف") for ph in p["photos"]]
        plein = len(p["photos"]) >= r["photos_max"]

        async def camera(ev):
            lien = await asyncio.to_thread(e.appel, api.lien_camera, p["type"], p["id"])
            if lien:
                await ouvrir_lien(e.page, lien["url"])
                e.message("صوّر الوجه في المتصفح، ثم ارجع إلى التطبيق واضغط على التحديث.", BLEU, 8000)

        async def album(ev):
            f = await choisir_fichier(e.page, images=True)
            if not f:
                return
            e.message("جارٍ تحليل الصورة…")
            res = await asyncio.to_thread(e.appel, api.ajouter_visage, p["type"], p["id"], f[0], f[1])
            if res:
                e.message(res["message"], COULEURS[res["niveau"]], 7000)
                e.recharger()

        return carte(
            ft.Row([ft.Column([ft.Text(p["nom"], size=16, weight=ft.FontWeight.BOLD),
                               ft.Text(p["code"], size=13, color=ft.Colors.GREY_700)], spacing=0, expand=True),
                    etiquette(f"{len(p['photos'])} / {r['photos_max']}", VERT if p["photos"] else ROUGE)]),
            ft.Row(photos, scroll=ft.ScrollMode.AUTO) if photos else ft.Text("بدون صورة", color=ft.Colors.GREY_600),
            ft.Row([ft.FilledTonalButton(content="الكاميرا", icon=ft.Icons.CAMERA_ALT, on_click=camera,
                                         disabled=plein or not pret),
                    ft.OutlinedButton(content="من الألبوم", icon=ft.Icons.PHOTO_LIBRARY, on_click=album,
                                      disabled=plein or not pret)], wrap=True))

    def supprimer(ph):
        res = e.appel(api.supprimer_visage, ph["id"])
        if res:
            e.succes(res["message"])
            e.recharger()

    entete = [ft.Row([choix])]
    if r["probleme"]:
        entete.append(carte(info(ft.Icons.WARNING_AMBER, r["probleme"], ROUGE, gras=True)))
    entete += [
        ft.Text(f"{r['avec_photo']} من {r['total']} لديهم صورة الوجه.", color=ft.Colors.GREY_800),
        carte(ft.ExpansionTile(
            title=ft.Text("كيف يعمل؟", weight=ft.FontWeight.BOLD), leading=ft.Icon(icon=ft.Icons.INFO_OUTLINE),
            controls=[ft.Text(t, size=13) for t in (
                "أضف صورة واضحة لوجه كل تلميذ وكل أستاذ: من الأمام، في ضوء جيد، وبدون نظارات شمسية. "
                "صورتان أفضل من واحدة.",
                "«الكاميرا» تفتح كاميرا الهاتف في المتصفح. «من الألبوم» لصورة موجودة في الهاتف.",
                "في الباب، يضغط التلميذ على «الدخول بالوجه» في شاشة الهاتف، والحضور يُسجَّل بنفس قواعد البصمة.",
                "الصور محفوظة في الموقع فقط ولا تراها إلا الإدارة. البصمة تبقى أدق من الوجه.")]), padding=4),
        ft.FilledButton(content="جرّب التعرف", icon=ft.Icons.FACE_RETOUCHING_NATURAL, on_click=tester, disabled=not pret),
    ]
    liste = [personne(p) for p in r["personnes"]]
    e.afficher("التعرف بالوجه", entete + (liste or [vide("لا يوجد أي شخص هنا.", ft.Icons.FACE)]), actions=e.boutons())


# ---------------------------------------------------------------- الرموز السرية
def codes(e, voir=None):
    r = e.appel(api.codes, voir)
    if r is None:
        e.afficher("الرموز السرية", [vide("تعذر تحميل الرموز.")], actions=e.boutons())
        return
    profs = r.get("profs", False)
    choix = ft.Dropdown(label="القسم", value=r["voir"] or None, dense=True,
                        options=[*[ft.DropdownOption(key=str(c["id"]), text=c["nom"]) for c in r["classes"]],
                                 ft.DropdownOption(key="profs", text="الأساتذة")],
                        on_select=lambda ev: e.aller("codes", voir=ev.control.value))

    def nouveau(x):
        def oui():
            res = e.appel(api.nouveau_code_prof if profs else api.nouveau_code, x["id"])
            if res:
                e.message(res["message"], VERT, 10000)
                e.recharger()

        e.confirmer("رمز جديد", f"إعطاء رمز سري جديد لـ {x['nom']}؟ الرمز القديم لن يعمل.", oui, "رمز جديد", BLEU)

    lignes = [ft.ListTile(
        title=ft.Text(x["nom"], weight=ft.FontWeight.W_600), subtitle=ft.Text(("PPR: " if profs else "") + x["cne"]),
        trailing=ft.Row([ft.Text(ltr(x["pin"]), size=18, weight=ft.FontWeight.BOLD,
                                 style=ft.TextStyle(font_family="monospace", letter_spacing=3)),
                         ft.IconButton(icon=ft.Icons.AUTORENEW, tooltip="رمز جديد", on_click=lambda ev, x=x: nouveau(x))],
                        tight=True, spacing=4)) for x in r["eleves"]]
    e.afficher("الرموز السرية", [
        ft.Row([choix]),
        carte(info(ft.Icons.KEY, "كل أستاذ عنده رمز سري من 6 أرقام. يكتبه في شاشة الباب فيُفتح له الباب دائماً."
                   if profs else "كل تلميذ عنده رمز سري من 6 أرقام. يكتبه في شاشة الباب إذا لم تعمل البصمة ولا "
                                 "الوجه، والحضور يُسجَّل بنفس القواعد."),
              info(ft.Icons.LOCK, "أعطِ كل واحد رمزه وحده: من يعرف رمز شخص آخر يستطيع فتح الباب مكانه. "
                                  "إذا عرفه أحد، اضغط «رمز جديد»."),
              info(ft.Icons.INFO_OUTLINE, "لطباعة ورقة لكل واحد: من الموقع، صفحة «الرموز السرية».")),
        carte(*lignes, padding=4) if lignes else vide("لا يوجد أي أستاذ." if profs else "لا يوجد أي تلميذ.",
                                                      ft.Icons.KEY),
    ], actions=e.boutons())

"""الدخول بالوجه: كنلقاو الوجه فالتصويرة (YuNet)، كنحولوه لـ 128 رقم (SFace)، ومن بعد كنقارنوه مع التصاور المسجلة.

خاص: pip install -r requirements.txt (فيه OpenCV)، والدوسي modeles_visage (جوج ملفات .onnx) حدا manage.py.
الموديلات: OpenCV Zoo (YuNet: MIT، SFace: Apache 2.0)."""
import threading
from pathlib import Path

from django.conf import settings

# التشابه (cosine) اللازم باش نقولو «هو نفس الشخص». OpenCV كينصح بـ 0.363، احنا أصعب باش ما نغلطوش فالشخص
SEUIL = getattr(settings, "VISAGE_SEUIL", 0.45)
SEUIL_PROF = SEUIL + 0.05    # الأستاذ: الباب كيتحل ليه، إذن خاص تشابه أقوى
MARGE = 0.06             # إلا كانو جوج أشخاص قراب بزاف من بعضياتهم، ما نقرروش (ما نسجلوش الحضور لواحد آخر)
DOUBLON = SEUIL + 0.10   # التسجيل: إلا كان الوجه كيشبه هاد القدر لشخص آخر، راه نفس الشخص (مسجل من قبل)
TAILLE_MIN = 60          # عرض الوجه بالبيكسل على الأقل: إلا كان صغير، الشخص بعيد على الكاميرا
COTE_MAX = 800           # كنصغرو التصويرة قبل التحليل
PHOTOS_MAX = 5           # الصور لكل تلميذ ولا أستاذ
DOSSIER = Path(getattr(settings, "VISAGE_MODELES", settings.BASE_DIR / "modeles_visage"))
DETECTEUR = "face_detection_yunet_2023mar.onnx"
RECONNAISSEUR = "face_recognition_sface_2021dec.onnx"

_verrou = threading.Lock()        # الموديلات كتخدم تصويرة وحدة فالمرة
_moteur = None


class MoteurIndisponible(Exception):
    """OpenCV ما منصبش، ولا شي ملف ديال الموديلات ناقص."""


def _charger():
    global _moteur
    if _moteur is None:
        try:
            import cv2
            import numpy
        except ImportError:
            raise MoteurIndisponible("opencv")
        for nom in (DETECTEUR, RECONNAISSEUR):
            if not (DOSSIER / nom).is_file():
                raise MoteurIndisponible(nom)
        try:
            import cv2.utils.logging as journal
            journal.setLogLevel(journal.LOG_LEVEL_ERROR)       # بلا التحذيرات ديال OpenCV فالـ terminal
        except (ImportError, AttributeError):
            pass
        detecteur = cv2.FaceDetectorYN.create(str(DOSSIER / DETECTEUR), "", (320, 320), 0.8, 0.3, 20)
        reconnaisseur = cv2.FaceRecognizerSF.create(str(DOSSIER / RECONNAISSEUR), "")
        _moteur = (cv2, numpy, detecteur, reconnaisseur)
    return _moteur


def probleme():
    """None إلا كان كلشي واجد، ولا شنو ناقص: "opencv" ولا سمية الملف."""
    try:
        with _verrou:
            _charger()
        return None
    except MoteurIndisponible as e:
        return str(e)


def analyser(donnees):
    """كيقرا التصويرة (bytes). كيرجع dict فيه erreur:
    None (مزيان: vecteur، miniature)، "image" (ماشي تصويرة)، "aucun" (حتى وجه)، "petit" (بعيد)، "plusieurs" (بزاف ديال الوجوه)."""
    with _verrou:
        cv2, np, detecteur, reconnaisseur = _charger()
        img = cv2.imdecode(np.frombuffer(donnees, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return {"erreur": "image"}
        h, w = img.shape[:2]
        echelle = COTE_MAX / max(h, w)
        if echelle < 1:
            img = cv2.resize(img, (round(w * echelle), round(h * echelle)), interpolation=cv2.INTER_AREA)

        # تصاور التيليفون كيكونو أحياناً ناعسين ولا مقلوبين: كنجربو نديرو التصويرة، وكناخدو الوضعية
        # اللي فيها الوجه واضح أكثر (الوجه المقلوب كيتلقى أحياناً ولكن بثقة قل)
        meilleur = None                       # (الثقة، التصويرة، الوجوه من الكبير للصغير)
        for rotation in (None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE, cv2.ROTATE_180):
            essai = img if rotation is None else cv2.rotate(img, rotation)
            detecteur.setInputSize((essai.shape[1], essai.shape[0]))
            _, trouves = detecteur.detect(essai)
            if trouves is None or not len(trouves):
                continue
            trouves = sorted(trouves, key=lambda v: v[2], reverse=True)
            confiance = float(trouves[0][14])
            if meilleur is None or confiance > meilleur[0]:
                meilleur = (confiance, essai, trouves)
            if rotation is None and confiance >= 0.9:      # التصويرة واقفة: ما كاين لاش نجربو الباقي
                break
        if meilleur is None:
            return {"erreur": "aucun"}
        _, img, visages = meilleur
        visage = visages[0]
        if len(visages) > 1 and visages[1][2] >= 0.6 * visage[2]:     # وجه آخر قريب بحالو: ما نعرفوش شكون
            return {"erreur": "plusieurs", "nb": len(visages)}
        if visage[2] < TAILLE_MIN:
            return {"erreur": "petit", "largeur": int(visage[2])}

        vecteur = reconnaisseur.feature(reconnaisseur.alignCrop(img, visage)).flatten().astype(np.float32)
        vecteur /= float(np.linalg.norm(vecteur)) + 1e-9

        # الصورة اللي كنحفظو: غير الوجه (مع شوية ديال الدوران)، 400 بيكسل على الأكثر
        x, y, lw, lh = (float(v) for v in visage[:4])
        cote = max(lw, lh) * 1.8
        cx, cy = x + lw / 2, y + lh / 2
        x0, y0 = max(0, int(cx - cote / 2)), max(0, int(cy - cote / 2))
        x1, y1 = min(img.shape[1], int(cx + cote / 2)), min(img.shape[0], int(cy + cote / 2))
        mini = img[y0:y1, x0:x1]
        if max(mini.shape[:2]) > 400:
            r = 400 / max(mini.shape[:2])
            mini = cv2.resize(mini, (round(mini.shape[1] * r), round(mini.shape[0] * r)), interpolation=cv2.INTER_AREA)
        _, jpeg = cv2.imencode(".jpg", mini, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return {"erreur": None, "vecteur": vecteur, "miniature": jpeg.tobytes(), "largeur": int(visage[2])}


def comparer(vecteur, sauf=None):
    """كيقارن الوجه مع كل التصاور المسجلة (الصورة الأحسن لكل شخص).
    كيرجع (personne، score، score ديال الشخص الثاني). personne: ("eleve", pk) ولا ("prof", pk)."""
    import numpy as np
    from .models import Visage
    lignes = list(Visage.objects.values_list("eleve_id", "prof_id", "vecteur"))
    if not lignes:
        return None, 0.0, 0.0
    matrice = np.frombuffer(b"".join(bytes(v) for _, _, v in lignes), np.float32).reshape(len(lignes), -1)
    meilleurs = {}
    for (eleve, prof, _), score in zip(lignes, matrice @ vecteur):
        personne = ("eleve", eleve) if eleve else ("prof", prof)
        if personne != sauf:
            meilleurs[personne] = max(meilleurs.get(personne, -1.0), float(score))
    if not meilleurs:
        return None, 0.0, 0.0
    classement = sorted(meilleurs.items(), key=lambda kv: kv[1], reverse=True)
    deuxieme = classement[1][1] if len(classement) > 1 else 0.0
    return classement[0][0], classement[0][1], deuxieme


def ressemblance(vecteur, photos):
    """أحسن تشابه مع الصور ديال شخص واحد (None إلا ما عندو حتى صورة)."""
    import numpy as np
    scores = [float(np.frombuffer(bytes(p.vecteur), np.float32) @ vecteur) for p in photos]
    return max(scores) if scores else None


def personne(cle):
    """("eleve", pk) ولا ("prof", pk) ← التلميذ ولا الأستاذ."""
    from .models import Eleve, Professeur
    if cle is None:
        return None
    modele = Eleve if cle[0] == "eleve" else Professeur
    return modele.objects.filter(pk=cle[1]).first()


def reconnaitre(donnees):
    """الباب: شكون هادا؟ كيرجع dict: erreur (نفس analyser، ولا "inconnu")، personne، score."""
    a = analyser(donnees)
    if a["erreur"]:
        return a
    cle, score, deuxieme = comparer(a["vecteur"])
    resultat = {"erreur": None, "score": round(score, 3), "deuxieme": round(deuxieme, 3), "personne": None}
    seuil = SEUIL_PROF if cle and cle[0] == "prof" else SEUIL
    if cle is None or score < seuil or score - deuxieme < MARGE:
        resultat["erreur"] = "inconnu"
    else:
        resultat["personne"] = personne(cle)
        if resultat["personne"] is None:
            resultat["erreur"] = "inconnu"
    return resultat

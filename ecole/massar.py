"""كيقرا ملف Excel ديال مسار (لائحة القسم)، وكيخرج القسم والتلاميذ. النقط ما كتهمناش."""
import re
import warnings
from datetime import date, datetime

import openpyxl

CODE_MASSAR = re.compile(r"^[A-Za-z]\d{9}$")


def _texte(v):
    return str(v).strip() if v is not None else ""


def _date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    m = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", _texte(v))
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def lire_massar(fichier):
    """كترجع (اسم القسم، [ {cne, nom, prenom, date_naissance}, ... ])."""
    with warnings.catch_warnings():                # مسار كيزيد «Data Validation» اللي ما كيهمناش
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(fichier, data_only=True).worksheets[0]

    classe = ""                                   # «القسم :» والقيمة ديالو فنفس السطر
    for row in ws.iter_rows(min_row=1, max_row=20):
        for i, cellule in enumerate(row):
            if _texte(cellule.value).startswith("القسم"):
                suite = [_texte(c.value) for c in row[i + 1:] if _texte(c.value)]
                if suite:
                    classe = suite[0]
                    break
        if classe:
            break

    entete, col = None, {}                        # السطر اللي فيه «رقم التلميذ» و «إسم التلميذ»
    for row in ws.iter_rows(min_row=1, max_row=40):
        for i, cellule in enumerate(row):
            t = _texte(cellule.value)
            if "رقم" in t and "التلميذ" in t:
                col["cne"] = i
            elif ("إسم" in t or "اسم" in t) and "التلميذ" in t:
                col["nom"] = i
            elif "تاريخ" in t:
                col["naissance"] = i
        if "cne" in col and "nom" in col:
            entete = row[0].row
            break
        col = {}
    if entete is None:
        raise ValueError("لم يتم العثور على لائحة التلاميذ في هذا الملف.")

    eleves = []
    for row in ws.iter_rows(min_row=entete + 1):
        cne = _texte(row[col["cne"]].value)
        if not CODE_MASSAR.match(cne):
            continue                              # سطر خاوي ولا سطر ديال العناوين
        mots = _texte(row[col["nom"]].value).split()
        eleves.append({
            "cne": cne.upper(),
            "nom": mots[0] if mots else "",                     # مسار: النسب هو الأول
            "prenom": " ".join(mots[1:]) if len(mots) > 1 else "",
            "date_naissance": _date(row[col["naissance"]].value) if "naissance" in col else None,
        })
    return classe, eleves

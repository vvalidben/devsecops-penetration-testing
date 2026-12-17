"""Met à jour soutenance_12_diapos.pptx : titre du sujet 9, pieds de page et captures.

Usage, depuis ce dossier : python update_slides.py
Les captures proviennent de figures/ (rendus des preuves archivées).
"""
from pathlib import Path

from PIL import Image
from pptx import Presentation

HERE = Path(__file__).resolve().parent
DECK = HERE / "soutenance_12_diapos.pptx"
FIG = HERE / "figures"
OLD_FOOTER = "EMSI — 5CIR · Qualité et conformité dans un pipeline CI/CD"
NEW_FOOTER = "EMSI — 5CIR · Pentest DevSecOps d'une infrastructure CI/CD"


def shape(slide, name):
    for sh in slide.shapes:
        if sh.name == name:
            return sh
    raise KeyError(name)


def set_text(sh, *paragraphs):
    """Remplace le texte en conservant la mise en forme du premier run de chaque paragraphe."""
    tf = sh.text_frame
    paras = list(tf.paragraphs)
    for i, text in enumerate(paragraphs):
        p = paras[min(i, len(paras) - 1)]
        if i >= len(paras):
            new = __import__("copy").deepcopy(p._p)
            tf._txBody.append(new)
            p = tf.paragraphs[-1]
        runs = p.runs
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    for p in list(tf.paragraphs)[len(paragraphs):]:
        p._p.getparent().remove(p._p)


def remove(slide, *names):
    for n in names:
        el = shape(slide, n)._element
        el.getparent().remove(el)


def place(slide, image, left, top, width, height):
    """Insère l'image centrée dans le cadre, en conservant ses proportions."""
    w, h = Image.open(image).size
    scale = min(width / w, height / h)
    pw, ph = int(w * scale), int(h * scale)
    slide.shapes.add_picture(str(image), left + (width - pw) // 2, top + (height - ph) // 2, pw, ph)


def fix_negative_extents(prs):
    """PowerPoint refuse d'ouvrir une forme de dimension négative : on la retourne (flip)."""
    fixed = 0
    for slide in prs.slides:
        for sh in slide.shapes:
            xfrm = sh._element.spPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}xfrm")
            if sh.height < 0:
                sh.top, sh.height = sh.top + sh.height, -sh.height
                xfrm.set("flipV", "0" if xfrm.get("flipV") == "1" else "1")
                fixed += 1
            if sh.width < 0:
                sh.left, sh.width = sh.left + sh.width, -sh.width
                xfrm.set("flipH", "0" if xfrm.get("flipH") == "1" else "1")
                fixed += 1
    return fixed


def main():
    prs = Presentation(str(DECK))
    print("formes corrigées :", fix_negative_extents(prs))
    s = prs.slides
    if s[0].shapes[1].text_frame.text.startswith("DevSecOps"):
        prs.save(str(DECK))
        print("contenu déjà à jour")
        return

    for slide in s:
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text_frame.text == OLD_FOOTER:
                set_text(sh, NEW_FOOTER)

    # 1. Titre du sujet 9
    set_text(shape(s[0], "Text 0"), "EMSI — Cycle ingénieur 5CIR · Ethical Hacking & Pentesting · Sujet 9")
    set_text(shape(s[0], "Text 1"), "DevSecOps Penetration Testing", "Audit avancé d'une infrastructure CI/CD")
    set_text(shape(s[0], "Text 2"), "Laboratoire Gitea · Jenkins · Docker  |  Pentest du pipeline, puis Gitleaks · Semgrep · Trivy")

    # 2. Abus de pipeline : capture du build d'une référence non revue
    sl = s[1]
    set_text(shape(sl, "Text 0"), "Un pipeline vert peut livrer un secret à un attaquant")
    set_text(shape(sl, "Text 1"),
             "Une branche non revue est construite sans approbation.",
             "Son build lit la variable globale de déploiement.",
             "Objectif : identifier, exploiter puis bloquer ces abus.")
    box = shape(sl, "Shape 2")
    remove(sl, "Text 3", "Text 4", "Shape 5", "Text 6")
    place(sl, FIG / "11_abus_pipeline.png", box.left, box.top, box.width, box.height)
    set_text(shape(sl, "Text 7"), "Un résultat vert prouve la construction, pas la sécurité du pipeline (CICD-SEC-4).")

    # 3. Frise : la phase 3 est le test d'intrusion
    set_text(shape(s[2], "Text 11"), "Pentest et preuves")

    # 6. Secrets et code : capture Gitleaks
    sl = s[5]
    box = shape(sl, "Shape 9")
    remove(sl, "Text 10", "Text 11")
    place(sl, FIG / "02_gitleaks_historique.png", box.left, box.top, box.width, box.height)

    # 11. Cas négatif / positif : captures des deux builds
    sl = s[10]
    for box_name, body, image in (("Shape 1", "Text 4", "07_build_negatif.png"),
                                  ("Shape 5", "Text 8", "08_build_positif.png")):
        box = shape(sl, box_name)
        remove(sl, body)
        top = box.top + 731520
        place(sl, FIG / image, box.left + 91440, top, box.width - 182880, box.top + box.height - top - 91440)
    set_text(shape(sl, "Text 9"), "Le FAILURE du cas négatif est le comportement attendu : aucune image n'est livrée.")

    prs.save(str(DECK))
    print("ok", DECK.name)


if __name__ == "__main__":
    main()

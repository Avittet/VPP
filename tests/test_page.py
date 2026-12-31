# -*- coding: utf-8 -*-
"""La page : chaque onglet s'affiche, pour chaque bateau et pour une page blanche ; boutons, menus, fichiers 3D et tables importées agissent. Demande marimo."""
from types import SimpleNamespace

import numpy as np
import pytest

from creer_fiches import LIVREES, VPP
from test_hydrostatique import WIGLEY, demi_wigley, nappe, stl
from test_plan_voilure import dxf, polyligne
from vpp import fiche
from vpp.appendices import TIRANT_EFFECTIF
from vpp.bateau import construire, lire_fiche
from vpp.equilibre import resoudre, sorties
from vpp.reperes import DEG, G, NOEUD, RHO_EAU
from vpp.tables import lire_csv
from vpp.voiles import contours

mo = pytest.importorskip("marimo")
from vpp import affichage, dessins  # noqa: E402 : après la vérification de marimo

PAGES = ("Bateau", "Voiles", "Fardage", "Appendices", "Coques", "Équilibre", "Résultats")
MODELES = PAGES[1:5]
vitesse = lambda b, TWS=12, TWA=60: resoudre(b, TWS * NOEUD, TWA * DEG).etat.vitesse
cliquer = lambda bouton: bouton._update(1)


class Fichiers(mo.ui.file):
    """Champ de fichiers déjà rempli. fichiers : {nom : contenu}."""

    def __init__(self, fichiers):
        super().__init__(multiple=True)
        self._remplis = [SimpleNamespace(name=n, contents=c) for n, c in fichiers.items()]

    @property
    def value(self):
        return self._remplis


def ouvrir(monkeypatch, depart="YD-41", page="Bateau", voilure="foc", TWS=12, TWA=45, tables=(), actives=False, ouvert=0, memoire=None, stl_coque=None, stl_appendice=None, plan=None, place=False):
    """Exécute la page avec cette fiche (ou ce bateau livré) et ces choix. Renvoie les variables qu'elle a calculées ; « recues » : les fiches que ses boutons ont écrites."""
    monkeypatch.chdir(VPP)
    import app as page_marimo
    ui, recues, messages, rien = mo.ui, [], [], lambda _: None
    d = fiche.lire(VPP / "public" / f"{depart}.xlsx") if isinstance(depart, str) else depart
    voilures = {"grand-voile et foc": "foc", "grand-voile et spi": "spi"}
    r = page_marimo.app.run(defs=dict(
        voilure_ui=ui.dropdown(voilures, value=next(n for n, v in voilures.items() if v == voilure)), TWS_ui=ui.slider(4, 30, 1, value=TWS), TWA_ui=ui.slider(30, 175, 1, value=TWA), page_ui=ui.tabs({p: "" for p in PAGES}, value=page),
        molette_ui=ui.switch(value=True), tables_ui=Fichiers(tables if isinstance(tables, dict) else {n: (VPP / "public" / n).read_bytes() for n in tables}), tables_actives=ui.switch(value=actives), stl_coque_ui=Fichiers(stl_coque or {}), stl_appendice_ui=Fichiers(stl_appendice or {}), plan_ui=Fichiers(plan or {}),
        unite_ui=ui.dropdown(["devinée"], value="devinée"), avant_ui=ui.dropdown(["deviné"], value="deviné"), place_ui=ui.checkbox(value=place),
        get_depart=lambda: d, set_depart=recues.append, get_avant=lambda: None, set_avant=rien, get_message=lambda: messages[-1] if messages else ("", []), set_message=messages.append, get_ouvert=lambda: ouvert, set_ouvert=rien,
        get_memoire=lambda: memoire or {}, set_memoire=rien))[1]
    return {**r, "recues": recues, "messages": messages}


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("bateau", list(LIVREES))
def test_chaque_page(monkeypatch, bateau, page):
    r = ouvrir(monkeypatch, bateau, page, memoire={"vents": ["12 nds"]})
    assert r["resultat"].converge and not r["refus"] and not r["manque"]


def tout_compter(d):
    """La fiche avec tous les termes facultatifs comptés à la fois : rugosité, jonctions, vagues de mer, effet de l'assiette, vagues du foil, embase."""
    coque = d["coques" if d["bateau"]["type"] == "multicoque" else "coque"]
    coque.update(rugosite=60.0, **(dict(k_vagues=20.0, k_tableau=70.0) if "k_vagues" in coque else {}))
    for l in d["appendices"]:
        l["rugosite"] = 20.0
    d["appendices"].append(fiche.ligne_vierge("appendices", nom="embase", role="embase", x=0.2 * fiche.longueur(d), z=-0.1, c_haut=0.25, b=0.35, epaisseur=0.24, moyeu=0.14))
    for x in construire(d).tous:
        for t, c in getattr(x, "composantes", {}).items():
            if x.choix[t] is None and t != "coque planante":                                 # elle remplace d'autres résistances
                d["methodes"]["coques" if x.nom.startswith("coque") else x.nom, t] = c.methodes[0].nom
    return d


@pytest.mark.parametrize("page", ["Voiles", "Appendices", "Coques", "Équilibre"])
@pytest.mark.parametrize("bateau", list(LIVREES))
def test_tous_les_termes_a_la_fois(monkeypatch, bateau, page):
    """Aucun onglet ne se vide quand tout est compté, et le bateau va moins vite."""
    d = tout_compter(LIVREES[bateau]())
    r = ouvrir(monkeypatch, d, page, ouvert=len(d["appendices"]) - 1)
    parts = r["resultat"].efforts
    assert r["resultat"].converge and not r["manque"] and not r["erreur"]
    assert all({"frottement", "rugosité", "forme", "vagues", "culot", "vagues de mer"} <= set(v[1]["parts"]) for n, v in parts.items() if n.startswith("coque")) and (parts["embase"][1]["trainee"] > 0 or bateau == "Moth")          # en vol, son embase est hors de l'eau
    assert vitesse(construire(d)) < vitesse(construire(LIVREES[bateau]()))


@pytest.mark.parametrize("page", ["Fardage", "Coques", "Équilibre"])
def test_tables_avec_colonnes_facultatives(monkeypatch, page):
    """Fardage avec sa force de côté (ClA_m2), coque avec le seul moment d'assiette (My_Nm) : la page les trace et les compte."""
    tables = {"fardage.csv": b"# element = fardage ; x_m = 6 ; z_m = 2\nAWA_deg ; CdA_m2 ; ClA_m2\n0 ; 9 ; 0\n40 ; 12 ; 9\n180 ; 9 ; 0\n", "coque.csv": b"# element = coque ; charge_kg = 9000\nvitesse_nds ; My_Nm\n0 ; 0\n30 ; -30000\n"}
    r = ouvrir(monkeypatch, "Gunboat 48", page, tables=tables, actives=True)
    assert r["resultat"].converge and not r["refus"] and not r["erreur"]
    assert "vague du bateau, table importée" in r["resultat"].efforts["coque sous le vent"][1]["parts"]


# ------------------------------------------------------------------------------------------------ remplir une fiche
@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("type_", [None, "monocoque", "multicoque"])
def test_page_blanche(monkeypatch, type_, page):
    """Cases toutes vides : chaque onglet s'affiche et la page dit ce qui manque au lieu d'une vitesse."""
    d = fiche.vierge()
    d["bateau"]["type"] = type_
    r = ouvrir(monkeypatch, d, page)
    assert r["resultat"] is None and not r["erreur"] and set(r["manque"]) == {"Bateau", "Voiles", "Appendices", "Coques"}


@pytest.mark.parametrize("bateau", list(LIVREES))
def test_construire_un_bateau_case_par_case(bateau):
    """D'une page blanche au bateau livré : la liste de ce qui manque raccourcit à chaque case utile, et la vitesse est la même à la fin."""
    modele, d = LIVREES[bateau](), fiche.vierge()
    d["dessin"], restes = modele["dessin"], []
    for f in ("bateau", "voiles", "coque", "coques"):
        for k, v in modele[f].items():
            d = {**d, f: {**d[f], k: v}}
            for figure in (dessins.plan_du_bateau(d), dessins.vue_de_dessus(d), dessins.dessin_voiles(d), dessins.dessin_voiles(d, "spi"), dessins.dessin_coque(d), dessins.dessin_coques(d)):
                figure.html()                                                                               # les dessins suivent, même à moitié remplis
            affichage.places(affichage.cases(d), d)
            restes.append(sum(map(len, fiche.manques(d).values())))
    assert restes[0] > restes[-1] > 0
    for f in fiche.LISTES:
        for i, l in enumerate(modele[f]):
            d = {**d, f: [*d[f], fiche.ligne_vierge(f, **{k: l[k] for k in ("nom", "role") if k in l})]}
            assert fiche.manques(d)
            for k, v in l.items():
                d[f][i] = {**d[f][i], k: v}
                dessins.plan_du_bateau(d), dessins.dessin_coques(d)
                if f == "appendices":
                    dessins.dessin_appendice(d[f][i]).html()
    d["vagues"], d["methodes"] = modele["vagues"], modele["methodes"]                                        # les menus aussi font partie du bateau
    assert not fiche.manques(d) and vitesse(construire(d)) == pytest.approx(vitesse(construire(modele)), abs=1e-9)


@pytest.mark.parametrize("nom", ["YD-41", "Laser"])
def test_forme_type_aux_dimensions_donnees(nom):
    """La carène dessinée sans 3D a l'aire et le centre donnés, pour la flottaison comme pour les sections, à 1,5 % près."""
    c = LIVREES[nom]()["coque"]
    x = 1 - (np.arange(2000) + 0.5) / 2000                                # depuis l'avant, de l'arrière à l'avant
    for aire, centre, bout in ((c["Aw"] / (c["Lwl"] * c["Bwl"]), c["LCF"] / c["Lwl"], None), (c["Cp"], c["LCB"] / c["Lwl"], 0.0)):
        y = dessins.courbe_type(aire, centre, bout, n=2000)
        assert (y.mean(), (x * y).sum() / y.sum(), y.max()) == pytest.approx((aire, centre, 1.0), rel=0.015)


def test_valeurs_ecrites_dans_la_page():
    """Une case changée remplace la valeur et sa source ; les autres restent. Une valeur impossible est dite, une valeur rare est seulement signalée."""
    d = LIVREES["YD-41"]()
    cases = affichage.cases(d)
    assert fiche.appliquer(d, cases.value) == d
    saisies = cases.value
    saisies["bateau"]["masse"], saisies["appendices"][0]["b"] = 7000.0, 2.2
    n = fiche.appliquer(d, saisies)
    assert (n["bateau"]["masse"], n["appendices"][0]["b"]) == (7000.0, 2.2) and n["sources"]["bateau"]["masse"] == n["appendices"][0]["source"] == fiche.CHANGE
    assert n["sources"]["bateau"]["nom"] == d["sources"]["bateau"]["nom"] and n["appendices"][1] == d["appendices"][1] and d["bateau"]["masse"] == 6500.0
    n["voiles"]["P"] = -3.0
    assert "négatif" in fiche.manques(n)["Voiles"][0]
    n["voiles"]["P"] = 30.0
    c = fiche.CHAMPS["voiles"]["P"]
    assert not fiche.manques(n) and fiche.hors_plage(c, 30.0, n) and not fiche.hors_plage(c, 16.6, n) and fiche.texte_plage(c, n) == "13 à 18"


@pytest.mark.parametrize("bateau", list(LIVREES))
def test_ajouter_et_retirer_un_appendice(monkeypatch, bateau):
    """Le bouton + ajoute un appendice aux cases vides : le VPP attend qu'elles soient remplies. Le retirer redonne le bateau de départ."""
    d = LIVREES[bateau]()
    r = ouvrir(monkeypatch, d, "Appendices")
    for role in ("quille", "dérive", "safran", "bulbe", "embase"):
        cliquer(r["ajouts"][role])
        plus = r["recues"][-1]
        l = plus["appendices"][-1]
        assert l["role"] == role and l["nom"] not in [a["nom"] for a in d["appendices"]] and l["c_haut"] is None and list(fiche.manques(plus)) == ["Appendices"]
        l.update(x=0.5 * fiche.longueur(d), z=-0.5, c_haut=0.5, c_bas=0.4, b=0.8, epaisseur=0.12, k_miroir=2.0, moyeu=0.14)
        s = ouvrir(monkeypatch, plus, "Appendices", ouvert=len(plus["appendices"]) - 1)
        assert s["resultat"].converge and len(s["titres"]) == len(plus["appendices"])
        cliquer(s["retraits"]["appendices"])
        assert s["recues"][-1]["appendices"] == d["appendices"]


def test_boutons_des_autres_listes(monkeypatch):
    """Fardage, courbe de redressement, équipage, charges : ajouter puis retirer une ligne ; les vagues suivent les charges."""
    d = LIVREES["YD-41"]()
    r = ouvrir(monkeypatch, d, "Fardage")
    cliquer(r["ajouts"]["mât"])
    assert r["recues"][-1]["fardage"][-1]["nom"] == "mât 2"
    cliquer(r["retraits"]["fardage"][0])
    assert [l["nom"] for l in r["recues"][-1]["fardage"]] == ["mât", "gréement", "bôme"]
    r = ouvrir(monkeypatch, d, "Coques")
    cliquer(r["retraits"]["stabilite"][-1])
    assert len(r["recues"][-1]["stabilite"]) == len(d["stabilite"]) - 1
    r = ouvrir(monkeypatch, d, "Bateau")
    cliquer(r["ajouter_equipage"])
    assert fiche.manques(r["recues"][-1])["Bateau"] == ["équipage : masse, x, y au rappel, négatif au vent, z"]
    cliquer(r["boutons"]["nouveau"])
    assert r["recues"][-1] == fiche.vierge()
    cliquer(r["boutons"]["Laser"])
    assert r["recues"][-1]["bateau"]["nom"] == "Laser"
    d = LIVREES["Gunboat 48"]()
    r = ouvrir(monkeypatch, d, "Coques")
    cliquer(r["retraits"]["charges"][0])
    n = r["recues"][-1]
    assert len(n["charges"]) == len(n["vagues"]["R"]) == 6 and vitesse(construire(n)) == pytest.approx(vitesse(construire(d)), rel=2e-3)


def test_sans_safran():
    """Un bateau sans safran se calcule, barre dans l'axe, avec une alerte ; sans aucun appendice, il ne se calcule pas."""
    d = LIVREES["YD-41"]()
    d["appendices"] = d["appendices"][:1]
    r = resoudre(construire(d), 12 * NOEUD, 60 * DEG)
    assert r.converge and r.etat.barre == 0 and "Pas de safran" in r.alertes[0]
    d["appendices"] = []
    with pytest.raises(fiche.ErreurFiche, match="s'opposer à la force des voiles"):
        construire(d)


# ------------------------------------------------------------------------------------------------ fichiers 3D
@pytest.mark.parametrize("type_", ["monocoque", "multicoque"])
def test_coque_en_3d(monkeypatch, type_):
    """Un STL remplit toutes les cases de la coque : il ne reste rien à y demander, et le bateau se calcule."""
    d = LIVREES["YD-41" if type_ == "monocoque" else "Gunboat 48"]()
    vide = fiche.vierge()
    d = {**d, "coque": vide["coque"], "coques": {**vide["coques"], "k": 0.3}, "charges": [], "stabilite": [], "vagues": None, "bateau": {**d["bateau"], "masse": RHO_EAU * WIGLEY if type_ == "multicoque" else 6000.0, "z_G": 0.3}}
    if type_ == "monocoque":
        F = demi_wigley(60, 24, 1.2) * [11.5 / 14, 3.2 / 1.4, 0.75]
    else:
        F = demi_wigley(60, 24, 1.2)
    r = ouvrir(monkeypatch, d, "Coques", stl_coque={"essai.stl": stl(F / 0.001)})
    assert not r["erreur_3d"] and r["sens_3d"][0] == "mm" and r["resultat"] is None
    cliquer(r["mesurer"])
    n = r["recues"][-1]
    f = "coque" if type_ == "monocoque" else "coques"
    assert not fiche.manques(n) and "essai.stl" in n["sources"][f]["Lwl" if f == "coque" else "L"] and "essai.stl" in r["messages"][-1][1][0]
    assert n["coque" if f == "coque" else "coques"]["Lwl" if f == "coque" else "L"] == pytest.approx(11.5 if f == "coque" else 14.0, rel=0.01)
    assert resoudre(construire(n), 12 * NOEUD, 60 * DEG).converge
    assert vitesse(construire(fiche.lire(fiche.ecrire(n)))) == pytest.approx(vitesse(construire(n)), rel=1e-3)


def test_appendice_en_3d(monkeypatch):
    """Une quille en trapèze : cordes, envergure, flèche et épaisseur sont remplies ; sa place seulement si on le demande."""
    s, t = np.linspace(0, 1.9, 9), np.linspace(0, 2 * np.pi, 81)
    corde = (1.0 - 0.22 * s / 1.9)[:, None]
    P = np.stack(np.broadcast_arrays(6.0 - 0.22 * (s / 1.9)[:, None] - corde * (1 - np.cos(t)) / 2, 0.075 * corde * np.sin(t) * (1 + 0.6 * np.cos(t)), -0.4 - s[:, None]), -1)
    d, epaisseur = LIVREES["YD-41"](), 0.15 * float((np.sin(t) * (1 + 0.6 * np.cos(t))).max())
    voulu = {k: d["appendices"][0][k] for k in ("c_haut", "c_bas", "b", "fleche")}
    d["appendices"][0] = {**d["appendices"][0], **dict.fromkeys((*voulu, "x", "z"))}
    for place in (False, True):
        r = ouvrir(monkeypatch, d, "Appendices", stl_appendice={"quille.stl": stl(nappe(P))}, place=place)
        cliquer(r["mesurer"])
        l = r["recues"][-1]["appendices"][0]
        assert {k: l[k] for k in voulu} == pytest.approx(voulu, rel=0.03) and l["epaisseur"] == pytest.approx(epaisseur, rel=0.02)
        assert (l["x"], l["z"]) == (pytest.approx((6.0, -0.4), abs=0.02) if place else (None, None))


def test_plan_de_voilure_dans_la_page(monkeypatch):
    """Un DXF lu, dessiné et mesuré depuis la page : les cases des voiles sont remplies, avec leur source ; les menus laissent en retirer une. Un mauvais fichier est refusé avec un message."""
    d = LIVREES["YD-41"]()
    plan = {"voiles.dxf": dxf([e for c in contours(d["voiles"]).values() for e in polyligne(c)], 6)}
    vide = {**d, "voiles": {**fiche.vierge()["voiles"], **{k: d["voiles"][k] for k in ("reglable", "flat_min", "ris_min")}}}
    r = ouvrir(monkeypatch, vide, "Voiles", plan=plan, place=True)
    assert not r["erreur_plan"] and r["resultat"] is None and [m.value for m in r["roles_ui"].elements.values()] == [0, 1, None]
    cliquer(r["mesurer"])
    n = r["recues"][-1]
    assert not fiche.manques(n) and "voiles.dxf" in n["sources"]["voiles"]["P"] and "46,64 m²" in r["messages"][-1][1][0]
    assert vitesse(construire(n)) == pytest.approx(vitesse(construire(d)), rel=1e-3)
    figure = dessins.contours_lus(r["plan"].voiles, {0: "grand-voile"}, "essai")
    assert [t["name"] for t in figure.traces][:2] == ["grand-voile", "n° 2"] and figure.html()
    r = ouvrir(monkeypatch, "YD-41", "Voiles", plan={"photo.dxf": b"pas un plan"})
    assert "photo.dxf" in r["erreur_plan"] and r["plan"] is None and r["mesurer"]._args.args["disabled"] and r["resultat"].converge


def test_fichier_3d_illisible(monkeypatch):
    r = ouvrir(monkeypatch, "YD-41", "Coques", stl_coque={"photo.stl": b"pas une 3D" * 30})
    assert "photo.stl" in r["erreur_3d"] and r["solide"] is None and r["mesurer"]._args.args["disabled"] and r["resultat"].converge


# ------------------------------------------------------------------------------------------------ classeur Excel
@pytest.mark.parametrize("bateau", list(LIVREES))
def test_fiche_ecrite_puis_relue(bateau):
    """Le classeur garde tout : valeurs, sources, méthodes choisies, dessin."""
    d = LIVREES[bateau]()
    d["methodes"] = {("coques", "frottement"): "Hughes 1954 (choix de l'ORC)"}
    n = fiche.lire(fiche.ecrire(d))
    assert {k: v for k, v in n.items() if k != "sources"} == {k: v for k, v in d.items() if k != "sources"}
    assert n["sources"]["bateau"]["masse"] == d["sources"]["bateau"]["masse"]
    assert construire(n).coques[0][0].choix["frottement"].nom.startswith("Hughes")
    assert fiche.lire(VPP / "public" / f"{bateau}.xlsx") == fiche.lire(fiche.ecrire(LIVREES[bateau]()))          # fiche livrée à jour


def test_fiche_mal_remplie():
    """Erreurs dites avec la feuille, la ligne et la case ; un nombre écrit « 1,5 » en texte est compris."""
    from io import BytesIO

    from openpyxl import load_workbook
    contenu = fiche.ecrire(LIVREES["YD-41"]())

    def changer(feuille, case, v):
        wb, s = load_workbook(BytesIO(contenu)), BytesIO()
        wb[feuille][case] = v
        wb.save(s)
        return s.getvalue()
    assert fiche.lire(changer("bateau", "B6", "6500,5"))["bateau"]["masse"] == 6500.5
    for feuille, case, v, message in (("bateau", "B6", "lourd", r"\[masse\] » : nombre attendu, lu « lourd »"), ("bateau", "B5", "pédalo", "« pédalo » n'est pas permis"), ("voiles", "A7", "guindant", "grandeur inconnue"),
                                      ("appendices", "C3", "place", "colonne « place » inconnue")):
        with pytest.raises(fiche.ErreurFiche, match=message):
            fiche.lire(changer(feuille, case, v))
    # une case retirée depuis se lit, sans effet
    from openpyxl import load_workbook as ouvrir_classeur
    wb, s = ouvrir_classeur(BytesIO(contenu)), BytesIO()
    wb["voiles"].append(["vide sous les voiles (m) [jour]", 0.4])
    wb.save(s)
    assert fiche.lire(s.getvalue()) == fiche.lire(contenu)
    # le libellé peut changer d'une version à l'autre, et une colonne nouvelle manquer : seul le code compte
    assert fiche.lire(changer("voiles", "A7", "un autre libellé (m) [E]"))["voiles"]["E"] == 5.6
    assert fiche.lire(changer("appendices", "C3", None))["appendices"][0]["x"] is None


# ------------------------------------------------------------------------------------------------ formules, menus, résultats
@pytest.mark.parametrize("bateau", list(LIVREES))
def test_chaque_onglet_de_formules(bateau):
    """Pour chaque élément et chaque composante : entrées du bateau, comparaison, courbe et détail de chaque méthode."""
    b = lire_fiche(VPP / "public" / f"{bateau}.xlsx")
    r, vus, a_choisir = resoudre(b, 12 * NOEUD, 50 * DEG), 0, set()
    for page, noms in (("Voiles", ["voiles"]), ("Fardage", ["fardage"]), ("Appendices", [a.nom for a in b.elements if hasattr(a, "role")]), ("Coques", [b.coques[0][0].nom, *([] if b.multicoque else ["stabilité"])])):
        for nom in noms:
            x = b.element(nom)
            affichage.composantes([("effort", x)], r, affichage.menus(x, lambda *_: None)) if page != "Fardage" else affichage.fardage(x, r, affichage.menus(x, lambda *_: None))
            if nom != "stabilité":
                dessins.apercu(x, b, r, {}).html()
            for t, c in affichage.onglets(page, x).items():
                valeurs, exemples = affichage.valeurs_du_bateau(page, x, t, c, r)
                affichage.bloc_formules(c, affichage.saisies(c, valeurs), x.choix.get(t), affichage.tables_comparables(x, t, {}, r), exemples)
                a_choisir |= {(t, n) for n in exemples}
                vus += 1
    # le bateau donne toutes les entrées, sauf celles-ci, signalées comme exemples ; le Moth ne compte ni le sillage de son mât de foil ni la formule de Keuning
    attendues = {("portance", "creux"), ("portance", "incidence"), ("un cylindre, pour comparer", "d"), ("un cylindre, pour comparer", "h")}
    attendues |= {("sillage de la quille", n) for n in ("AR_quille", "CL_quille")} | {("traînée induite", n) for n in ("F", "T", "effilement")} if bateau == "Moth" else set()
    assert vus > 25 and a_choisir == attendues


@pytest.mark.parametrize("bateau, element", [(n, x.nom) for n in LIVREES for x in construire(LIVREES[n]()).tous if getattr(x, "composantes", {})])
def test_chaque_choix_du_menu(bateau, element):
    """Chaque méthode de chaque menu, « non comptée » comprise, donne un équilibre ; retirer une résistance n'ajoute jamais plus de 0,01 nd de retard."""
    b = lire_fiche(VPP / "public" / f"{bateau}.xlsx")
    reference = resoudre(b, 14 * NOEUD, 60 * DEG).etat.vitesse
    freins = {"traînée parasite", "traînée visqueuse", "traînée induite", "frottement", "forme", "vagues", "culot"}
    x = b.element(element)
    for t, c in x.composantes.items():
        avant = x.choix[t]
        for m in (*c.methodes, *([None] if c.facultative else [])):
            if m is not avant:
                b.choisir(x.nom, t, m.nom if m else affichage.NON)
                r = resoudre(b, 14 * NOEUD, 60 * DEG)
                assert r.converge, (x.nom, t, m and m.nom)
                if m is None and t in freins and avant:
                    assert r.etat.vitesse > reference - 0.01 * NOEUD, (x.nom, t)
        x.choix[t] = avant
        b.decollages.clear()
    assert resoudre(b, 14 * NOEUD, 60 * DEG).etat.vitesse == pytest.approx(reference, abs=1e-6)


def test_trainee_induite_jamais_comptee_deux_fois():
    """Quille passée à la ligne portante : elle quitte la formule de Keuning, qui ne garde que le safran."""
    b = lire_fiche(VPP / "public" / "YD-41.xlsx")
    avant = resoudre(b, 12 * NOEUD, 45 * DEG)
    b.choisir("quille", "traînée induite", "Ligne portante, appendice par appendice")
    apres = resoudre(b, 12 * NOEUD, 45 * DEG)
    assert "traînée induite" in apres.efforts["quille"][1]["parts"] and "traînée induite" not in avant.efforts["quille"][1]["parts"]
    assert apres.efforts["traînée induite"][1]["trainee"] < 0.1 * avant.efforts["traînée induite"][1]["trainee"]
    b.choisir("safran", "traînée induite", affichage.NON)
    assert "traînée induite" not in resoudre(b, 12 * NOEUD, 45 * DEG).efforts and b.element("safran").choix["traînée induite"] is None
    assert b.element("quille").choix["traînée induite"] is not TIRANT_EFFECTIF


def test_menus_de_la_page(monkeypatch):
    """Un choix fait dans un menu est gardé dans la fiche, appliqué au calcul et affiché."""
    r = ouvrir(monkeypatch, page="Coques")
    libre = r["resultat"].etat.vitesse
    r["menus"]["vagues de mer"]._update(["Résistance ajoutée par la mer, ORC"])
    d = r["recues"][-1]
    assert d["methodes"] == {("coques", "vagues de mer"): "Résistance ajoutée par la mer, ORC"}
    r = ouvrir(monkeypatch, d, "Coques")
    assert 0.97 < r["resultat"].etat.vitesse / libre < 0.999 and r["resultat"].efforts["coque"][1]["parts"]["vagues de mer"][0] > 20
    r = ouvrir(monkeypatch, {**LIVREES["Gunboat 48"](), "methodes": {("coques", "culot"): affichage.NON}}, "Coques")
    assert all("culot" not in r["resultat"].efforts[f"coque {c}"][1]["parts"] for c in ("sous le vent", "au vent"))


def test_remarques_a_cote_des_menus():
    """Ce qui remplace une composante est dit : coque planante, table importée, forme déjà contenue dans la série de Delft."""
    lire = lambda nom: lire_fiche(VPP / "public" / f"{nom}.xlsx")
    remarque = lambda b, nom: {t: (m, v, texte) for t, m, v, _, texte in affichage.etat(b.element(nom), resoudre(b, 12 * NOEUD, 60 * DEG))}
    b = lire("Laser")
    assert "série de Delft" in remarque(b, "coque")["forme"][2]
    b.choisir("coques", "coque planante", "Savitsky")
    r = remarque(b, "coque")
    assert r["vagues"][1] is None and r["vagues"][2] == "remplacée par la coque planante" and r["coque planante"][1] > 50
    b = lire("YD-41")
    b.importer(*lire_csv((VPP / "public" / "exemple_quille.csv").read_text(encoding="utf-8")))
    r = remarque(b, "quille")
    assert r["portance"][1] > 1000 and r["portance"][2] == "lue dans la table importée" and r["traînée induite"][1] is None and "traînée, table importée" in r


def test_resultats(monkeypatch):
    """Quatre figures et une polaire ; toutes les sorties existent pour tous les points ; elles se téléchargent."""
    r = ouvrir(monkeypatch, page="Résultats", memoire={"vents": ["8 nds", "16 nds"]})
    points = r["points"]
    assert {v for v, _ in points} == {8, 16} and len(points) > 25 and len({tuple(s) for s in points.values()}) == 1
    courbes = [t for t in dessins.polaire(points).traces if t["showlegend"]]                    # distance au centre : la vitesse ; angle depuis le haut : le TWA
    assert [t["name"] for t in courbes] == ["TWS 8 nds", "TWS 16 nds"]
    for t, vent in zip(courbes, (8, 16)):
        lus = {round(float(np.degrees(np.arctan2(x, y)))): float(np.hypot(x, y)) for x, y in zip(t["x"], t["y"])}
        assert lus == pytest.approx({a: s["vitesse (nds)"] for (v, a), s in points.items() if v == vent}, rel=1e-4)
    b, res = r["bateau"], r["resultat"]
    s = sorties(b, res)
    assert s["poussée du vent vers l'avant (N)"] == pytest.approx(s["résistance totale de l'eau (N)"], rel=1e-3) and len(s) > 40


def test_choix_du_spi(monkeypatch):
    """Asymétrique d'office. Le symétrique va moins vite au vent de travers, plus vite près du vent arrière ; la case le garde dans la fiche et dans son classeur."""
    d = LIVREES["YD-41"]()
    symetrique = {**d, "voiles": {**d["voiles"], "type_spi": "symétrique"}}
    assert fiche.lire(fiche.ecrire(symetrique))["voiles"]["type_spi"] == "symétrique" and not fiche.manques({**d, "voiles": {**d["voiles"], "type_spi": None}}, "spi")
    a, s = construire(d, "spi"), construire(symetrique, "spi")
    assert vitesse(a, 10, 110) > 1.01 * vitesse(s, 10, 110) and vitesse(s, 10, 170) > 1.01 * vitesse(a, 10, 170)
    r = ouvrir(monkeypatch, symetrique, "Voiles", voilure="spi", TWA=150)
    assert r["resultat"].converge and r["cases"].value["voiles"]["type_spi"] == "symétrique"


def test_spi_et_tables(monkeypatch):
    noms = ("exemple_voiles.csv", "exemple_fardage.csv", "exemple_quille.csv", "exemple_coque.csv")
    assert ouvrir(monkeypatch, page="Voiles", voilure="spi", TWA=120)["resultat"].converge
    for page in (*MODELES, "Équilibre"):
        for actives in (False, True):
            r = ouvrir(monkeypatch, page=page, tables=noms, actives=actives, memoire={"Coques": "vagues", "Voiles": "portance", "Appendices": "portance"})
            assert r["resultat"].converge and not r["refus"] and set(r["tables"]) == {"voiles", "fardage", "quille", "coque"}


def test_moth_en_vol_et_dans_l_eau(monkeypatch):
    """La page dit si le bateau vole, garde les formules de sa coque avec ses propres valeurs, et donne les mêmes sorties en vol et dans l'eau."""
    vol, eau = (ouvrir(monkeypatch, "Moth", "Coques", TWS=v) for v in (12, 6))
    assert vol["resultat"].etat.vol and not eau["resultat"].etat.vol and any("Il ne décolle pas" in a for a in eau["resultat"].alertes)
    etats = [{t: (v, texte) for t, _, v, _, texte in affichage.etat(r["bateau"].element("coque"), r["resultat"])} for r in (vol, eau)]
    assert etats[0]["frottement"] == (0.0, "en vol, la coque ne touche pas l'eau") and etats[1]["frottement"][0] > 5 and etats[1]["frottement"][1] == ""
    assert not vol["exemples_choisis"] and vol["essais"].value["Sm"] == pytest.approx(vol["bateau"].coques[0][0].S0, rel=1e-3)
    assert list(sorties(vol["bateau"], vol["resultat"])) == list(sorties(eau["bateau"], eau["resultat"]))
    assert sorties(vol["bateau"], vol["resultat"])["part du poids portée par les foils"] > 0.6


def test_forces_vues_de_cote():
    """Les flèches de la figure d'équilibre : leur somme est nulle et leurs moments aussi, en vol comme dans l'eau ; le bateau est dessiné à son altitude."""
    b = lire_fiche(VPP / "public" / "Moth.xlsx")
    for TWS in (6, 12):
        r = resoudre(b, TWS * NOEUD, 60 * DEG)
        forces, W = dessins.forces_du_bateau(b, r), b.masse * G
        F = sum(np.array(f) for _, _, f, _ in forces)
        M = sum(np.cross(p, f) for _, p, f, _ in forces)
        assert r.converge and np.abs(F).max() < 1e-3 * W and np.abs(M[:2]).max() < 0.02 * W, (TWS, F, M)
        d = LIVREES["Moth"]()
        coque = next(t for t in dessins.plan_du_bateau(d, posee=dessins.pose(d, b, r), forces=forces).traces if t["name"] == "coque")
        assert (min(coque["y"]) > 0.4) == r.etat.vol


def test_foil_dessine_comme_il_est_calcule():
    """Un calage positif lève le bord d'attaque d'un foil, que son bout soit au vent ou sous le vent."""
    l = next(a for a in LIVREES["Moth"]()["appendices"] if a["nom"] == "foil avant")
    for cant in (90.0, -90.0):
        repere = dessins._aileron({**l, "cant": cant, "calage": 5.0})[0]
        assert repere.vecteur((1.0, 0.0, 0.0))[2] == pytest.approx(np.sin(5 * DEG), abs=1e-9)


def test_table_pour_un_autre_bateau(monkeypatch):
    """La table de quille ne va pas au Gunboat 48 : elle est refusée avec un message, le reste continue."""
    r = ouvrir(monkeypatch, "Gunboat 48", "Appendices", tables=("exemple_quille.csv",), actives=True)
    assert r["resultat"].converge and "pas d'élément de ce nom" in r["refus"][0]

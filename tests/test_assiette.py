# -*- coding: utf-8 -*-
"""Assiette (ΣMy) : inertie de flottaison et recul de la poussée contre une coque de Wigley, assiette à l'arrêt, six équations refaites à la main, tables importées."""
from io import BytesIO
from math import cos, degrees, radians, sin, tan

import numpy as np
import pytest
from openpyxl import load_workbook

from creer_fiches import LIVREES, VPP
from test_hydrostatique import B, L, T, WIGLEY, demi_wigley
from vpp import fiche
from vpp.bateau import construire, lire_fiche
from vpp.coques import ASSIETTE
from vpp.equilibre import resoudre
from vpp.hydrostatique import Coque3D
from vpp.reperes import DEG, G, NOEUD, RHO_AIR, RHO_EAU
from vpp.tables import lire_csv
from vpp.vent import vent_apparent

bateau = lambda nom: construire(LIVREES[nom]())
equilibre = lambda b, vent=14, angle=60, **options: resoudre(b, vent * NOEUD, angle * DEG, **options)
A_FLOT = [n for n in LIVREES if not LIVREES[n]()["bateau"]["altitude"]]                    # le Moth, qui vole, a les mêmes contrôles dans test_foils.py


def test_inertie_et_recul_de_la_poussee():
    """Flottaison en parabole : I_L = B·L³/30, soit Aw·L²/20. La coque est ensuite vraiment inclinée de 1°, étrave en haut : sa poussée recule comme le dit la formule."""
    m = Coque3D(demi_wigley()).mesurer(RHO_EAU * WIGLEY)[0]
    assert m["I_L"] == pytest.approx(B * L**3 / 30, rel=3e-3) and m["I_L"] == pytest.approx(m["Aw"] * L**2 / 20, rel=3e-3)
    a, F = radians(1), demi_wigley(franc_bord=1.2) - [L / 2, 0, 0]
    inclinee = Coque3D(np.stack([F[..., 0] * cos(a) - F[..., 2] * sin(a), F[..., 1], F[..., 0] * sin(a) + F[..., 2] * cos(a)], -1))
    _, r, eau = inclinee.flotter(RHO_EAU * WIGLEY)
    # le milieu de la coque, à la flottaison d'origine, est au point (x0, z0) du fichier incliné ; on revient aux axes du bateau
    x0 = (F[..., 0] * cos(a) - F[..., 2] * sin(a)).min()
    vu = ASSIETTE._calcul(poids=1.0, charge=RHO_EAU * WIGLEY, I_L=m["I_L"], assiette=1.0, x_G=0.0, x_B=0.0, z_G=0.0, z_B=m["z_B"], g=G, rho=RHO_EAU)
    assert -(r["B"][0] + x0) == pytest.approx(vu["bras"], rel=0.02)                            # distance horizontale entre un poids placé au milieu et la poussée


@pytest.mark.parametrize("nom", A_FLOT)
def test_assiette_a_l_arret(nom):
    """Sans force, l'assiette vaut l'angle où le poids se retrouve au-dessus de la poussée ; nulle si le x du centre de gravité n'est pas donné."""
    d = LIVREES[nom]()
    repos = lambda b, a: sum(ASSIETTE._calcul(**c.rappel(a, b.masse / len(b.coques), b.masse / len(b.coques)))["My"] for c, _ in b.coques)
    assert repos(construire(d), 0.0) == pytest.approx(0.0, abs=1e-6 * d["bateau"]["masse"] * G)
    c = construire(d).coques[0][0]
    e = ASSIETTE._calcul(**c.rappel(0.0, d["bateau"]["masse"] / (2 if d["bateau"]["type"] == "multicoque" else 1)))
    x_G, z = c.gravite[0] - 0.02 * fiche.longueur(d), c.gravite[1] - c.rappel(0.0, d["bateau"]["masse"])["z_B"]       # centre de gravité reculé de 2 % de la longueur : l'étrave monte
    attendue = degrees(np.arctan(0.02 * fiche.longueur(d) / (e["BM"] - z)))
    assert 0 < attendue < 5 and repos(construire({**d, "bateau": {**d["bateau"], "x_G": x_G}}), radians(attendue)) == pytest.approx(0.0, abs=2e-3 * d["bateau"]["masse"] * G)


@pytest.mark.parametrize("nom", A_FLOT)
@pytest.mark.parametrize("vent, angle", [(10, 45), (18, 100)])
def test_six_equations_refaites_a_la_main(nom, vent, angle):
    """Forces et moments sommés sans le module des repères, puis tournés dans les axes du bateau : le poids et la poussée doivent les équilibrer autour de sa longueur et de sa largeur."""
    b = bateau(nom)
    r, W = equilibre(b, vent, angle), b.masse * G
    e = r.etat
    assert r.converge and all(abs(getattr(r.total, q)) < 2e-4 * W for q in ("Fx", "Fy", "Fz", "Mx", "My", "Mz"))
    F, M = np.zeros(3), np.zeros(3)
    for nom_, (torseurs, _) in r.efforts.items():
        for t in torseurs:
            f = np.array((t.Fx, t.Fy, t.Fz))
            if f.any():                                                                        # les couples purs sont ceux du poids et de la poussée : à retrouver
                F, M = F + f, M + np.array((t.Mx, t.My, t.Mz)) + np.cross((t.x, t.y, t.z), f)
    assert np.abs(F).max() < 2e-4 * W
    longueur, travers = M[0] * cos(e.derive) - M[1] * sin(e.derive), M[0] * sin(e.derive) + M[1] * cos(e.derive)
    redresse = W * b.multicoque["bras"] * e.redressement if b.multicoque else W * b.element("stabilité").bras(e.gite / DEG)
    assert longueur == pytest.approx(-redresse, abs=2e-3 * W)
    rappel = sum(ASSIETTE._calcul(**v)["My"] for c, _ in b.coques for m, v, _ in r.efforts[c.nom][1]["calculs"] if m is ASSIETTE)
    assert travers == pytest.approx(-rappel, abs=2e-3 * W)


def test_sens_de_l_assiette():
    """La poussée des voiles, en hauteur, enfonce l'étrave ; plus de vent l'enfonce plus ; un centre de gravité plus en arrière la relève."""
    d = LIVREES["Gunboat 48"]()
    calme, fort = (equilibre(construire(d), v).etat.assiette for v in (8, 14))
    recule = equilibre(construire({**d, "bateau": {**d["bateau"], "x_G": 5.7}})).etat.assiette
    assert fort < calme < 0 and recule > fort + 1 * DEG


def test_assiette_non_comptee():
    """Comme dans S2 : l'assiette reste nulle et ΣMy n'est pas résolue, toutes les autres équations le sont."""
    b = bateau("YD-41")
    b.choisir("coques", "assiette", "non comptée")
    r = equilibre(b)
    assert r.converge and r.etat.assiette == 0 and abs(r.total.My) > 1e3 and abs(r.total.Mx) < 10


def test_table_du_moment_de_la_vague():
    """Un moment qui lève l'étrave, donné par une table : l'assiette change de moment / raideur, et la résistance de vagues reste celle du bateau."""
    b, M = bateau("YD-41"), -9000.0
    avant = equilibre(b)
    b.importer(*lire_csv(f"# element = coque\nvitesse_nds ; My_Nm\n0 ; {M}\n30 ; {M}\n"))
    apres = equilibre(b)
    raideur = b.masse * G * ASSIETTE._calcul(**b.coques[0][0].rappel(0.0, b.masse))["BM"]                 # N·m par radian
    assert b.coques[0][0].table is None and apres.etat.assiette - avant.etat.assiette == pytest.approx(-M / raideur, rel=0.05)


def test_portance_du_fardage():
    """Table avec CdA et ClA : la traînée suit le vent, la portance lui est perpendiculaire, vers l'avant et sous le vent."""
    b, CdA, ClA = bateau("Gunboat 48"), 10.0, 8.0
    b.importer(*lire_csv(f"# element = fardage ; x_m = 6 ; z_m = 2\nAWA_deg ; CdA_m2 ; ClA_m2\n0 ; {CdA} ; {ClA}\n180 ; {CdA} ; {ClA}\n"))
    r = equilibre(b)
    (t,), e = r.efforts["fardage"][0], r.etat
    v = vent_apparent(e, t.z)
    q, a = 0.5 * RHO_AIR * v["AWS"] ** 2, (v["AWA"] * DEG + e.derive)                                    # angle compté depuis la route
    assert (t.Fx, t.Fy) == pytest.approx((q * (ClA * sin(a) - CdA * cos(a)), q * (CdA * sin(a) + ClA * cos(a))), rel=1e-6)


def test_ancienne_fiche():
    """Les premières fiches donnaient le x du centre de gravité avec la coque planante, code [lcg] : il est repris dans la feuille « bateau »."""
    classeur, contenu = load_workbook(VPP / "public" / "YD-41.xlsx"), BytesIO()
    feuille = classeur["coque"]
    feuille.append(["x du centre de gravité (m) [lcg]", 5.2, None, "essai"])
    classeur.save(contenu)
    d = fiche.lire(contenu.getvalue())
    assert (d["bateau"]["x_G"], d["sources"]["bateau"]["x_G"]) == (5.2, "essai") and lire_fiche(contenu.getvalue()).coques[0][0].gravite[0] == 5.2

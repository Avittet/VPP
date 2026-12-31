# -*- coding: utf-8 -*-
"""Crée les fiches des bateaux. Chaque valeur porte sa source.

    python tests/outils/creer_fiches.py        écrit public/*.xlsx et les tables d'exemple
"""
import sys
from math import atan, cos, degrees, pi, radians, sin
from pathlib import Path

VPP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VPP))
from vpp.fiche import CHAMPS, LISTES, UNIQUES, arrondi, ecrire, ligne_vierge, vierge  # noqa: E402


# ------------------------------------------------------------------------------------------------ aides
def fiche(source, dessin=None, vagues=None, **feuilles):
    """Fiche remplie. Feuilles à une valeur par grandeur : {grandeur : valeur ou (valeur, source)} ; listes : [ligne]. source : celle des valeurs qui n'en donnent pas."""
    d = {**vierge(), "dessin": dessin or {}, "vagues": vagues}
    for f in UNIQUES:
        for k, v in feuilles.pop(f, {}).items():
            assert k in CHAMPS[f], (f, k)
            v, s = v if isinstance(v, tuple) else (v, source)
            d[f][k], d["sources"][f][k] = arrondi(v), s
    for f in LISTES:
        d[f] = [ligne_vierge(f, **{"source": source, **{k: arrondi(v) for k, v in l.items()}}) for l in feuilles.pop(f, [])]
    assert not feuilles, feuilles
    return d


def fardage_orc(FBAV, B, LOA, HBI, x_mat, mat, largeur_mat, longueur_mat, I, haubans, bome=None, equipiers=0, x_equipage=0.0):
    """ORC VPP 2025, éq. 5.29 et table 5.11, p. 50-51. haubans : somme des diamètres des câbles (m) ; bome : (longueur, x, hauteur au-dessus de l'eau)."""
    e = lambda nom, h, l_face, l_cote, Cd_face, Cd_cote, x, z, source, c_gite=None: dict(nom=nom, h=h, l_face=l_face, l_cote=l_cote, Cd_face=Cd_face, Cd_cote=Cd_cote, c_gite=c_gite, x=x, z=z, source=source)
    lignes = [e("coque", FBAV, B, LOA, 0.816, 0.816, LOA / 2, 0.66 * FBAV, "ORC, éq. 5.29 : franc-bord moyen × largeur ou longueur ; hauteur du centre : 0,66 × franc-bord", 0.75),
              e("mât", mat, largeur_mat, longueur_mat, 0.4, 0.6, x_mat, HBI + mat / 2, "ORC, table 5.11, mât avec sa voile"),
              e("gréement", I, haubans, haubans, 1.2, 1.2, x_mat, HBI + I / 2, "ORC, table 5.11 : Cd 1,0 + 0,2 pour les barres de flèche ; largeur : diamètres de tous les câbles côte à côte")]
    if bome:
        lignes.append(e("bôme", 0.15, 0.0, bome[0], 0.8, 0.8, bome[1], bome[2], "absente de la table de l'ORC, ajoutée d'après l'Excel du DPEA ; de face, elle est derrière le mât"))
    if equipiers:
        lignes.append(e("équipage", 1.0, 0.25, 0.5 * equipiers, 1.08, 1.08, x_equipage, HBI + 0.5, f"ORC, table 5.11 : 0,25 m² de face ; 0,5 m² de côté par équipier ({equipiers})"))
    return lignes


def aileron(nom, role, x, z, c_haut, c_bas, b, recul_bas, epaisseur, source, y=None, cant=None):
    """Quille ou safran trapézoïdal d'un monocoque. recul_bas : recul du bord d'attaque en bas (m)."""
    return dict(nom=nom, role=role, x=x, y=y, z=z, cant=cant, c_haut=c_haut, c_bas=c_bas, b=b, fleche=round(degrees(atan((recul_bas + 0.25 * c_bas - 0.25 * c_haut) / b)), 2), epaisseur=epaisseur, k_miroir=2.0,
                source=f"{source} ; la coque ferme le haut : effet miroir de 2")


def bulbe(x, z, longueur, hauteur, largeur, source):
    return dict(nom="bulbe", role="bulbe", x=x, z=z, c_haut=longueur, b=hauteur, epaisseur=largeur / longueur, source=source)


def contours(cote, face, dessus):
    """Feuille « dessin », contours tracés à l'œil. Chaque vue : {partie : [(abscisse, ordonnée)]} ; côté : x et z ; face : y et z ; dessus : x et y."""
    return {**{("côté", p): [(x, 0.0, z) for x, z in pts] for p, pts in cote.items()}, **{("face", p): [(0.0, y, z) for y, z in pts] for p, pts in face.items()}, **{("dessus", p): [(x, y, 0.0) for x, y in pts] for p, pts in dessus.items()}}


REGLAGES = dict(reglable=(0.0, "ni pataras ni bastaques réglables"), flat_min=(0.6, "ORC, d'après Fossati 2006"), ris_min=(0.6, "choix de ce VPP"))

# ------------------------------------------------------------------------------------------------ YD-41
LIVRE = "données de Python-VPP (licence MIT), d'après Larsson et al., Principles of Yacht Design"
EXCEL = "Excel du DPEA"
SUPPOSE = "supposé"


def yd41():
    """YD-41, données publiées avec Python-VPP ; ce qui y manque vient de l'Excel du DPEA."""
    x_mat, HBI = 6.9, 1.5
    return fiche(
        LIVRE,
        bateau=dict(nom="YD-41", type="monocoque", masse=6500.0, gite_max=(30.0, "choix de ce VPP")),
        voiles=dict(x=(x_mat, SUPPOSE), z=HBI + 1.0, P=16.6, E=5.6, MQW=4.2, MHW=2.8, MTW=1.45, MUW=0.7, I=16.2, J=5.1, LP=5.4, z_foc=HBI, z_ecoute=(2.0, SUPPOSE),
                    type_spi="asymétrique", x_spi=(12.6, SUPPOSE), z_spi=(2.0, SUPPOSE), z_tete_spi=(18.0, SUPPOSE), SFL=(6.6, SUPPOSE), SHW=(8.5, SUPPOSE), S_spi=150.0, **REGLAGES),
        fardage=fardage_orc(1.5, 4.2, 12.5, HBI, x_mat, 18.0, 0.12, 0.12, 16.2, 0.04, (5.6, x_mat - 2.8, 2.5)),
        coque=dict(volume=6.05, Lwl=11.9, Bwl=3.18, Tc=0.4, LCB=(6.468, EXCEL), LCF=(6.812, EXCEL), Cp=(0.56, EXCEL), Cm=(0.715, EXCEL), Aw=(26.34, EXCEL), S0=28.2, x_avant=(11.9, SUPPOSE)),
        stabilite=[dict(gite=g, GZ=GZ) for g, GZ in ((0.0, 0.0), (10.0, 0.40), (20.0, 0.73), (30.0, 0.96), (40.0, 1.10))],
        appendices=[aileron("quille", "quille", 6.0, -0.4, 1.00, 0.78, 1.90, 0.22, 0.15, f"{LIVRE} ; x : {EXCEL}"),
                    aileron("safran", "safran", 0.9, -0.15, 0.48, 0.22, 1.15, 0.13, 0.12, f"{LIVRE} ; un safran central, x, z et épaisseur supposés")],
        dessin=contours(
            cote={"coque": [(0, 0), (-0.35, 1.42), (2, 1.42), (5, 1.45), (8, 1.50), (10.5, 1.57), (12.15, 1.65), (11.9, 0)],
                  "roof": [(3.1, 1.43), (3.25, 1.90), (5, 1.95), (6.9, 1.91), (8.1, 1.75), (9, 1.53)]},
            face={"coque": [(1.59, 0), (1.95, 0.6), (2.1, 1.45), (0, 1.55)], "roof": [(1.2, 1.50), (1.0, 1.92), (0, 1.98)]},
            dessus={"coque": [(-0.35, 0), (-0.35, 1.55), (1, 1.80), (3, 2.02), (5, 2.10), (7, 2.0), (9, 1.55), (10.5, 1.0), (11.6, 0.42), (12.15, 0)],
                    "roof": [(3.1, 0), (3.1, 1.15), (5.5, 1.2), (7.2, 1.0), (8.6, 0.45), (9, 0)], "cockpit": [(0.1, 0), (0.1, 0.75), (3, 0.75), (3, 0)]}))


# ------------------------------------------------------------------------------------------------ Laser
REGLE = "règlement de classe ILCA 2020, p. 37 à 40"
DAY = "Day 2017"


def laser():
    """Laser (ILCA 7), barreur de 80 kg et 1,83 m, 5 kg de vêtements : le cas de base de l'article de Day."""
    masse, volume, Lwl = 165.0, 165.0 / 1025, 3.80
    Bwl, Tc = 0.291 * Lwl, 0.291 * Lwl / 11.755
    corde, haut, c_s, h_s = 0.341 / cos(radians(22)), 0.680 * cos(radians(22)), 0.203 / cos(radians(22)), 0.527 * cos(radians(22))
    e = lambda nom, h, l_face, l_cote, Cd, x, z, source, c_gite=None: dict(nom=nom, h=h, l_face=l_face, l_cote=l_cote, Cd_face=Cd, Cd_cote=Cd, c_gite=c_gite, x=x, z=z, source=source)
    return fiche(
        f"{DAY}, table 2",
        bateau=dict(nom="Laser", type="monocoque", masse=(masse, f"barreur 80 kg, vêtements 5 kg, bateau gréé 80 kg ({DAY}, p. 17 et 28)"), z_G=(0.42, "12 cm au-dessus du pont, supposé"), gite_max=(25.0, "choix de ce VPP")),
        voiles={k: v if isinstance(v, tuple) else (v, REGLE) for k, v in dict(x=3.02, z=0.93, P=5.12, E=2.75, MQW=2.345, MHW=1.76, MTW=0.99, quete=11.0, reglable=(0.0, "ni pataras ni bastaques"),
                                                                             flat_min=(0.42, "minimum mesuré en soufflerie (ORC, p. 36)"), ris_min=(1.0, "pas de ris")).items()},
        fardage=[e("coque", 0.30, 1.37, 4.23, 0.816, 2.1, 0.20, f"Cd de l'ORC ; franc-bord moyen 0,30 m ; surfaces : {DAY}, éq. 7", 0.68),
                 e("mât", 5.12, 0.064, 0.064, 0.15, 2.6, 3.4, f"Cd 0,15 dans le fourreau de la voile ({DAY}, p. 13)"), e("bas du mât", 0.60, 0.064, 0.064, 0.8, 3.0, 0.6, "mât nu de l'ORC"),
                 e("barreur", 1.0, 0.525, 0.313, 1.0, 1.5, 0.5, f"Cd × A de {DAY}, éq. 8 et 9 : 2,08 m² de peau, 32,6 % de face et 21,9 % de côté, abri du cockpit 20 % ; Cd pris à 1, hauteur à 1 m")],
        coque=dict(volume=(volume, "masse / 1025"), Lwl=Lwl, Bwl=Bwl, Tc=Tc, LCB=0.532 * Lwl, LCF=0.532 * Lwl / 0.941, Cp=0.552, Cm=0.757, Aw=volume ** (2 / 3) / 0.103, I0=(0.0002164 * masse - 0.014572, f"{DAY}, éq. 14"),
                   B=(1.10, SUPPOSE)),
        appendices=[dict(nom="dérive", role="dérive", x=2.26, z=-Tc, c_haut=corde, c_bas=corde, b=haut, fleche=22.0, epaisseur=0.033 / 0.341, k_miroir=2.0,
                         source=f"0,680 × 0,341 m, 33 mm d'épaisseur, inclinée de 22° lue sur le plan ; 2,40 m au pont ({REGLE}) ; corde et envergure mesurées à l'horizontale et à la verticale"),
                    dict(nom="safran", role="safran", x=0.0, z=0.0, c_haut=c_s, c_bas=c_s, b=h_s, fleche=22.0, epaisseur=0.020 / 0.203, k_miroir=2.0, source=f"0,527 × 0,203 m, 20 mm d'épaisseur, incliné de 22°, derrière le tableau ({REGLE})")],
        equipage=[dict(nom="barreur", masse=85.0, x=1.5, y=-0.956, z=0.42, source=f"95 % de 55 % de la taille, depuis l'axe ({DAY}, p. 23)")],
        dessin=contours(
            cote={"coque": [(0, 0), (0, 0.25), (1, 0.25), (2, 0.27), (3, 0.31), (4, 0.37), (4.23, 0.38), (4.1, 0.2), (3.8, 0)]},
            face={"coque": [(0.553, 0), (0.66, 0.15), (0.685, 0.27), (0, 0.31)]},
            dessus={"coque": [(0, 0), (0, 0.53), (0.8, 0.63), (1.7, 0.685), (2.5, 0.66), (3.2, 0.5), (3.8, 0.25), (4.23, 0)], "cockpit": [(0.8, 0), (0.8, 0.28), (1.95, 0.28), (2.35, 0.06), (2.35, 0)]}))


# ------------------------------------------------------------------------------------------------ Moth à foils
MOTH = "Beaver et Zseleczky 2009"


def moth():
    """International Moth : coque « Hungry Beaver » et foils du constructeur n° 2 de Beaver et Zseleczky, mesurés en bassin. 18 pouces d'immersion en vol, comme dans leurs essais."""
    m, lb, L, T, photo = 0.0254, 0.4536, 11 * 0.3048, 6.2 * 0.0254, f"mesuré sur la photo de couverture de {MOTH}, à 10 cm près"
    B, masse, x_av, x_ar, mat, b_av, b_ar = 13.6 * m, 240 * lb, 1.70, -0.55, 1.00, 38.83 * m, 30.9 * m
    aile = lambda nom, x, z, b, S, ep, reglage, page: dict(nom=nom, role="foil", x=x, y=b / 2, z=z, cant=90.0, c_haut=S * m * m / b, c_bas=S * m * m / b, b=b, epaisseur=ep, k_miroir=1.0, CL0=0.33, cp_corde=0.40, calage_min=reglage[0], calage_max=reglage[1],
                                                               source=f"{MOTH}, fig. {page}, constructeur n° 2 : NACA 63-412, portance nulle à −3° ; origine au bout sous le vent ; réglage : plage essayée, volet compris (2,2° de volet valent 1° de foil)")
    pied = lambda nom, role, x, c, ep, b: dict(nom=nom, role=role, x=x, z=-T, c_haut=c * m, c_bas=c * m, b=b, epaisseur=ep, k_miroir=2.0, source=f"corde et épaisseur : {MOTH}, fig. 13, constructeur n° 2 ; longueur supposée ; le foil ferme le bas : effet miroir de 2")
    e = lambda nom, h, l_face, l_cote, Cd, x, z, source: dict(nom=nom, h=h, l_face=l_face, l_cote=l_cote, Cd_face=Cd, Cd_cote=Cd, x=x, z=z, source=source)
    fardage = f"choisi pour retrouver la traînée mesurée à 24° du vent : 0,34 m² sans barreur, 0,59 à 0,76 m² avec ({MOTH}, tableau 2)"
    d = fiche(
        MOTH,
        bateau=dict(nom="Moth", type="monocoque", masse=(masse, f"240 livres, équipage compris ({MOTH}, fig. 2)"), x_G=(x_ar + 0.75 * (x_av - x_ar), f"trois quarts du poids sur le foil avant ({MOTH}, p. 6)"), z_G=(0.70, SUPPOSE), gite_max=(30.0, f"contre-gîte essayée : 0 à 30° ({MOTH}, p. 14)"),
                    altitude=(T + mat - 18 * m, f"foils 18 pouces sous l'eau ({MOTH}, p. 6)")),
        voiles=dict(x=(2.35, photo), z=(1.10, photo), P=(5.10, "guindant de 5,185 m au plus (règle 8.3 de la classe, 2005)"), E=(2.10, photo), MQW=(1.95, SUPPOSE), MHW=(1.70, SUPPOSE), MTW=(1.25, SUPPOSE), MUW=(0.90, SUPPOSE), MHB=(0.45, SUPPOSE), quete=(5.0, photo),
                    S_gv=(8.0, "8,00 m² au plus (règle 9.1 de la classe, 2005) ; 8,25 m² aujourd'hui"), reglable=(0.0, SUPPOSE), flat_min=(0.42, "minimum mesuré en soufflerie (ORC, p. 36)"), ris_min=(0.7, "un Moth ne prend pas de ris : une voile réduite imite ici l'écoute choquée")),
        fardage=[e("coque et ailes", 0.45, 0.36, 3.355, 0.5, 1.5, 0.25, fardage), e("barreur", 1.0, 0.20, 0.20, 1.08, 1.2, 0.7, fardage), e("mât", 5.1, 0.05, 0.05, 0.15, 2.2, 3.6, "Cd 0,15 dans le fourreau de la voile (Day 2017, p. 13)"),
                 e("bas du mât et câbles", 1.0, 0.06, 0.06, 1.0, 2.4, 0.7, SUPPOSE)],
        coque=dict(volume=(masse / 1025, "masse / 1025"), Lwl=L, Bwl=B, Tc=T, LCB=0.537 * L, LCF=0.554 * L, Cp=0.661, Cm=0.904, Aw=0.734 * L * B, S0=16.85 * 0.3048**2, A_tableau=0.196 * 0.904 * B * T, k=(0.20, "calé sur leurs mesures de résistance, tableau 1 : à 6 % près en moyenne au-dessus de 4 nds, de 25 à 100 % du poids")),
        appendices=[pied("mât de foil", "dérive", x_av, 4.71, 0.71 / 4.71, mat), pied("safran", "safran", x_ar, 4.66, 0.66 / 4.66, mat - 0.05),
                    aile("foil avant", x_av, -T - mat, b_av, 158.4, 0.59 / 4.67, (-3.0, 7.0), 11), aile("foil arrière", x_ar, -T - mat + 0.05, b_ar, 124.5, 0.54 / 4.61, (-5.0, 4.0), 12)],
        equipage=[dict(nom="barreur", masse=78.0, x=1.15, y=-1.35, z=0.55, source=f"2,5 à 3 fois le poids du bateau ({MOTH}, p. 2) ; au rappel, 0,2 m au-delà des 2,25 m de large de la classe, supposé")],
        dessin=contours(
            cote={"coque": [(0, 0), (0, 0.30), (1.2, 0.27), (2.4, 0.30), (3.36, 0.34), (3.353, 0)],
                  "tige du safran": [(0, 0.22), (x_ar, 0.22), (x_ar, -T), (-0.60, -T), (-0.60, 0.27), (0, 0.27)]},              # relie le safran à la coque ; dessin seulement, forme supposée
            face={"coque": [(0.17, 0), (0.19, 0.30), (0, 0.30)], "ailes": [(0.19, 0.30), (1.125, 0.62), (1.125, 0.57), (0.19, 0.24)]},
            dessus={"coque": [(0, 0), (0, 0.13), (0.8, 0.17), (1.6, 0.18), (2.4, 0.13), (3.353, 0)], "ailes": [(0.35, 0.17), (0.30, 1.125), (1.75, 1.125), (2.0, 0.16)],
                    "tige du safran": [(0, 0), (0, 0.02), (-0.60, 0.02), (-0.60, 0)]}))
    d["methodes"] = {("coque", "vagues"): "Michell, coque de Wigley", ("coque", "forme"): "Facteur de forme k", ("coque", "gîte"): "non comptée", ("coque", "culot"): "Culot de Hoerner, ORC"}
    for n in ("mât de foil", "safran"):                                                       # en vol, plus de coque au-dessus : la ligne portante plutôt que les formules de Delft
        d["methodes"].update({(n, "portance"): "Ligne portante", (n, "effet de la coque"): "non comptée", (n, "traînée induite"): "Ligne portante, appendice par appendice", (n, "centre de poussée"): "Milieu de l'envergure"})
    d["methodes"]["safran", "sillage de la quille"] = "non comptée"
    return d


# ------------------------------------------------------------------------------------------------ Gunboat 48
PLAN = "lu sur le plan à 5 cm près"
# charge (kg), tirant d'eau (m), surface mouillée (m²), maître-couple (m²), tableau (m²), résistance de vagues de Michell (N) à 6, 8 ... 20 nds ; coque de forme type, 14 m et 0,60 m de tirant d'eau pour 4 t
COQUE_GUNBOAT = ((1000, .28, 7.7, .193, 0., (30, 206, 305, 356, 399, 438, 473, 502)), (2500, .46, 13.1, .372, 0., (50, 276, 646, 803, 894, 970, 1037, 1096)),
                 (4000, .60, 17.4, .524, .028, (50, 254, 865, 1154, 1285, 1377, 1456, 1523)), (5500, .72, 20.9, .667, .107, (47, 234, 1015, 1417, 1577, 1671, 1745, 1805)),
                 (7000, .83, 24.2, .808, .198, (46, 223, 1169, 1693, 1888, 1989, 2061, 2115)), (8500, .94, 27.2, .947, .293, (49, 221, 1334, 1991, 2228, 2338, 2409, 2459)),
                 (10200, 1.05, 30.7, 1.106, .405, (55, 230, 1543, 2360, 2652, 2774, 2845, 2889)))


def gunboat48():
    """Catamaran de croisière rapide, deux coques dans l'eau, une dérive sous le vent. Données de l'essai de décembre."""
    y, publie = 2.79, "dimensions publiées par le chantier"
    e = lambda nom, h, l_face, l_cote, Cd_face, Cd_cote, x, z, source: dict(nom=nom, h=h, l_face=l_face, l_cote=l_cote, Cd_face=Cd_face, Cd_cote=Cd_cote, x=x, z=z, source=source)
    return fiche(
        PLAN,
        bateau=dict(nom="Gunboat 48", type="multicoque", masse=(9000.0, "estimée, en charge"), z_G=(1.45, "1,9 m au-dessus du centre de carène, comme dans S2"), entraxe=(2 * y, publie), part_redressement=(1.0, "coque au vent à fleur d'eau, comme dans S2")),
        voiles=dict(x=8.03, z=3.75, P=15.55, E=7.4, MQW=7.05, MHW=6.3, MTW=4.9, MHB=2.7, S_gv=(91.0, publie), I=15.2, J=4.87, LP=3.865, z_foc=2.1, z_ecoute=3.0, avance=0.35, S_foc=(36.0, publie), **REGLAGES),
        fardage=[e("coques", 1.83, 2.54, 13.7, 0.816, 0.816, 7.4, 1.21, "ORC, table 5.11 ; deux coques de face (2 × 1,27 m), une de côté ; franc-bord 1,83 m"),
                 e("mât", 16.9, 0.18, 0.32, 0.4, 0.6, 8.0, 11.4, "ORC, table 5.11, mât avec sa voile ; section estimée"), e("gréement", 17.3, 0.035, 0.035, 1.2, 1.2, 8.2, 10.7, "ORC, table 5.11 ; câbles côte à côte, estimés"),
                 e("nacelle", 1.43, 4.4, 3.36, 0.79, 1.05, 6.3, 2.1, "partie entre les coques et roof ; Cd : ORC Superyacht 2025, § 3.4.4 ; dimensions équivalentes, choisies pour garder le fardage total de l'essai de décembre"),
                 e("équipage", 1.0, 0.25, 2.0, 1.08, 1.08, 4.0, 3.0, "ORC, table 5.11 : quatre personnes")],
        coques=dict(L=(14.3, publie), k=(0.30, "S2"), x_etrave=(14.74, "longueur de coque : portance à l'étrave"), z_portance=(-0.45, "mi-tirant d'eau")),
        charges=[dict(charge=float(w), T=T, S=S, A_maitre=Am, A_tableau=At, x_carene=6.2, source="coque de forme type mise à l'échelle") for w, T, S, Am, At, _ in COQUE_GUNBOAT],
        vagues={"vitesses": [float(v) for v in range(6, 21, 2)], "R": [[float(r) for r in c[5]] for c in COQUE_GUNBOAT]},
        appendices=[dict(nom="dérive", role="dérive", x=8.05, y=y, z=-0.60, c_haut=0.67, c_bas=0.67, b=1.5, fleche=0.0, epaisseur=0.12, k_miroir=2.0, CL0=0.242, cp_corde=0.40, e=0.7, CD0=0.008,
                         source=f"{PLAN} ; NACA 2412 supposé ; la coque ferme le haut ; centre de poussée à 40 % de la corde (S2)")]
                   + [dict(nom=f"safran {c}", role="safran", x=1.12, y=cote * y, z=-0.35, c_haut=0.28, c_bas=0.28, b=1.1, fleche=0.0, epaisseur=0.10, k_miroir=1.0, CL0=0.0, cp_corde=0.25, e=0.7, CD0=0.008,
                           source=f"{PLAN} ; haut écarté de la coque : pas d'effet miroir") for c, cote in (("sous le vent", 1), ("au vent", -1))],
        dessin=contours(
            cote={"coque": [(0, 0), (0.1, 0.45), (1.4, 0.55), (1.6, 1.2), (2.6, 1.3), (2.8, 1.83), (8, 1.86), (13.9, 1.90), (14.74, 1.85), (14.55, 0.8), (14.3, 0)],
                  "nacelle": [(3, 1.83), (3.3, 3.0), (6.2, 3.15), (7.3, 3.05), (7.9, 2.5), (9.8, 1.86)]},
            face={"coque": [(2.15, 0), (2.2, 0.9), (2.2, 1.83), (3.42, 1.83), (3.47, 0.9), (3.43, 0)],
                  "nacelle": [(0, 0.80), (1.7, 0.80), (2.2, 0.95), (2.2, 1.83), (2.05, 2.75), (1.2, 3.10), (0, 3.15)]},
            dessus={"coque": [(0, 2.35), (0, 3.25), (3, 3.42), (8, 3.44), (12, 3.15), (14.74, 2.81), (12, 2.45), (8, 2.18), (3, 2.18)],
                    "nacelle": [(2.8, 0), (2.8, 2.2), (8.3, 2.2), (9.8, 1.6), (9.8, 0)], "poutre avant": [(13, 0), (13, 2.55), (13.18, 2.55), (13.18, 0)],
                    "trampoline": [(9.8, 0), (9.8, 2.3), (13, 2.5), (13, 0)]}))


LIVREES = {"YD-41": yd41, "Laser": laser, "Gunboat 48": gunboat48, "Moth": moth}


def exemples():
    """{nom de fichier : texte} : une table CSV par modèle, pour le YD-41. Elles montrent le format ; aucune ne vient d'un vrai calcul de voiles ou de fardage."""
    from vpp.appendices import LIGNE_PORTANTE
    from vpp.bateau import construire
    from vpp.coques import VAGUES_MICHELL
    from vpp.reperes import G, NOEUD, RHO_EAU
    n = lambda *v: " ; ".join(f"{x:.4g}" for x in v)
    q = construire(yd41()).element("quille")
    S, A = q.geometrie["S"], q.geometrie["AR_eff"]
    x_cp, s_cp = q.centre()

    def portante(i):
        CL = LIGNE_PORTANTE(incidence=i, CL0=0, AR_eff=A)["CL"]
        return CL, 0.008 + CL**2 / (pi * A * 0.9)
    voiles = ((10, .70, .06), (15, 1.10, .075), (20, 1.35, .10), (27, 1.45, .14), (35, 1.45, .19), (50, 1.42, .33), (70, 1.25, .48), (90, 1.00, .66), (120, .65, .95), (150, .25, 1.15), (180, 0, 1.18))
    return {
        "exemple_quille.csv": f"# element = quille ; repere = appendice ; surface_ref_m2 = {S:.4g} ; miroir = oui ; surface_libre = non ; visqueux = oui\n"
                              "# source = ligne portante, facteur d'Oswald 0,9 (exemple)\nincidence_deg ; CL ; CD ; x_cp_m ; s_cp_m\n"
                              + "\n".join(n(i, *portante(i), x_cp, s_cp) for i in range(-10, 15)),
        "exemple_voiles.csv": "# element = voiles ; source = valeurs inventées, pour montrer le format\nAWA_deg ; CL ; CD\n" + "\n".join(n(*v) for v in voiles),
        "exemple_fardage.csv": "# element = fardage ; x_m = 6 ; z_m = 3 ; source = valeurs inventées, pour montrer le format\nAWA_deg ; CdA_m2\n"
                               + "\n".join(n(i, 6 + 14 * sin(radians(i)) ** 2) for i in range(0, 181, 15)),
        "exemple_coque.csv": "# element = coque ; source = vagues de Michell, coque de Wigley de 11,9 × 3,18 × 0,40 m (exemple)\nvitesse_nds ; R_vagues_N\n"
                             + "\n".join(n(v / 2, VAGUES_MICHELL(V=v / 2 * NOEUD, Lwl=11.9, Bwl=3.18, Tc=0.40, g=G, rho=RHO_EAU)["R"] if v > 3 else 0) for v in range(0, 25)),
    }


if __name__ == "__main__":
    for nom, creer in LIVREES.items():
        (VPP / "public" / f"{nom}.xlsx").write_bytes(ecrire(creer()))
    for nom, texte in exemples().items():
        (VPP / "public" / nom).write_text(texte + "\n", encoding="utf-8")
    print("écrits dans public/ :", ", ".join([*LIVREES, *exemples()]))

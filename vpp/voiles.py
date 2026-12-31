# -*- coding: utf-8 -*-
"""Voiles. Tables et formules d'abord, une par composante, puis l'élément qui les additionne."""
from math import hypot, radians, tan

from .methode import Composante, Methode
from .reperes import NOEUD, RHO_AIR, torseur_dans_route
from .sources import ORC
from .tables import Courbe, colonne
from .vent import GRADIENT_ORC, vent_apparent


def _table(nom, source, AWA, cl, cd):
    return Courbe(AWA, cl, f"CL au plus, {nom}", f"{ORC}, {source}"), Courbe(AWA, cd, f"CD à portance nulle, {nom}", f"{ORC}, {source}")


# AWA (degrés), CL au plus, CD à portance nulle
_GV, _FOC = (0, 7, 9, 12, 28, 60, 90, 120, 150, 180), (7, 15, 20, 27, 50, 60, 100, 150, 180)
_SPI = (28, 41, 50, 60, 67, 75, 100, 115, 130, 150, 170, 180)
CL_GV, CD_GV = _table("grand-voile", "table 5.1, p. 41, jeu « low »", _GV,
                      (0.0, 0.86207, 1.05172, 1.16379, 1.34698, 1.35345, 1.26724, 0.93103, 0.38793, -0.11207),
                      (0.04310, 0.02586, 0.02328, 0.02328, 0.03259, 0.11302, 0.38250, 0.96888, 1.31578, 1.34483))
CL_GV_REGLABLE, CD_GV_REGLABLE = _table("grand-voile réglable", "table 5.1, p. 41, jeu « high »", _GV,
                                        (0.0, 0.94828, 1.13793, 1.25, 1.42681, 1.38319, 1.26724, 0.93103, 0.38793, -0.11207),
                                        (0.03448, 0.01724, 0.01466, 0.01466, 0.02586, 0.11302, 0.38250, 0.96888, 1.31578, 1.34483))
CL_FOC, CD_FOC = _table("foc", "table 5.4, p. 43, jeu « low »", _FOC,
                        (0.0, 1.0, 1.375, 1.45, 1.45, 1.25, 0.40, 0.0, -0.10), (0.05, 0.032, 0.031, 0.037, 0.25, 0.35, 0.73, 0.95, 0.90))
CL_FOC_REGLABLE, _ = _table("foc réglable", "table 5.4, p. 43, jeu « high »", _FOC, (0.0, 1.1, 1.475, 1.5, 1.45, 1.25, 0.40, 0.0, -0.10), CD_FOC.y)
CL_SPI_SYM, CD_SPI_SYM = _table("spi symétrique", "table 5.7, p. 46", _SPI,
                                (-0.0236, 0.65965, 0.86143, 0.9918, 1.013, 1.0, 0.925, 0.827, 0.673, 0.391, 0.115, 0.0),
                                (0.18194, 0.26744, 0.33721, 0.41724, 0.471, 0.511, 0.58824, 0.632, 0.662, 0.702, 0.655, 0.635))
CL_SPI, CD_SPI = _table("spi asymétrique, amuré dans l'axe", "table 5.8, p. 46", _SPI,
                        (0.01738, 0.69825, 0.92, 1.08, 1.125, 1.13, 1.035, 0.885, 0.592, 0.24, 0.039, 0.0),
                        (0.15405, 0.235, 0.285, 0.335, 0.365, 0.4, 0.515, 0.565, 0.54, 0.42, 0.228, 0.195))
K_HAUTEUR = Courbe((0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80), (1.0, 1.2, 1.35, 1.44, 1.45, 1.37, 1.25, 1.13, 1.02, 0.94, 0.9, 0.845, 0.81, 0.8),
                   "Facteur de hauteur effective selon l'AWA", f"{ORC}, fig. 5.15, p. 54, lue à 0,01 près", lisse=True)

_AWA = ("degrés", 28.0, "vent apparent, mesuré depuis l'axe du bateau, perpendiculairement au mât")
_FLAT = ("", 1.0, "1 : voiles creuses ; en dessous : voiles aplaties")
_S = ("m²", 88.8, "surface de voilure")
_CL = ("", 1.38, "coefficient de portance")
_VOILES = dict(S_gv=("m²", 47.5, "surface de grand-voile"), S_foc=("m²", 41.3, "surface de foc"), S_spi=("m²", 0.0, "surface de spi"),
               reglable=("", 0.0, "0 : ni pataras ni bastaques ; 1 : gréement entièrement réglable"), symetrique=("", 0.0, "0 : spi asymétrique, amuré dans l'axe ; 1 : spi symétrique, sur tangon"))
_EMPIRIQUE = "coefficients empiriques, retouchés plusieurs fois par l'ORC pour suivre les performances des voiles réelles (dernière fois en 2016)"

PORTANCE_ORC = Methode(
    "Coefficients de portance de l'ORC", "réglée sur des voiliers réels", f"{ORC}, tables 5.1, 5.4, 5.7 et 5.8, éq. 5.36 et 5.48, p. 36 à 55", _EMPIRIQUE, dict(AWA=_AWA, **_VOILES, flat=_FLAT), """
    S      = S_gv + S_foc + S_spi                                          # m² ; surface de voilure
    CL_gv  = (1 - reglable)*CL_GV(AWA) + reglable*CL_GV_REGLABLE(AWA)      #    ; portance maximale de la grand-voile, table 5.1
    CL_foc = (1 - reglable)*CL_FOC(AWA) + reglable*CL_FOC_REGLABLE(AWA)    #    ; portance maximale du foc, table 5.4
    CL_spi = (1 - symetrique)*CL_SPI(AWA) + symetrique*CL_SPI_SYM(AWA)     #    ; portance maximale du spi, table 5.8, ou 5.7 s'il est symétrique
    CLmax  = (S_gv*CL_gv + S_foc*CL_foc + S_spi*CL_spi) / S                #    ; moyenne pondérée par les surfaces, éq. 5.36
    CL     = flat * CLmax                                                  #    ; coefficient de portance ; choisi par le réglage des voiles, éq. 5.48
""", "voiles bien réglées ; surface réelle de toile ; pas d'effet de masque du foc ou du spi", [("AWA", 0, 180, "AWA (degrés)"), ("flat", 0.42, 1, "flat (minimum mesuré en soufflerie)")],
    CL_GV=CL_GV, CL_GV_REGLABLE=CL_GV_REGLABLE, CL_FOC=CL_FOC, CL_FOC_REGLABLE=CL_FOC_REGLABLE, CL_SPI=CL_SPI, CL_SPI_SYM=CL_SPI_SYM)

PROFIL_MINCE = Methode(
    "Profil mince et ligne portante", "théorie", "théorie des profils minces, ligne moyenne parabolique, et ligne portante de Prandtl (S2)",
    "calcul d'un fluide parfait autour d'une plaque courbe, puis d'une aile de répartition elliptique", dict(
        incidence=("degrés", 5.0, "angle entre le vent apparent et la corde de la voile"), creux=("", 0.10, "flèche / corde : dépend de la coupe et des réglages, pas des dimensions"), S=_S, h_eff=("m", 25.6, "hauteur effective : calculée dans l'onglet « traînée induite »")), """
    A     = h_eff**2 / S                                    #    ; allongement effectif
    cl_2D = 2*pi * (radians(incidence) + 2*creux)           #    ; profil mince
    CL    = cl_2D / (1 + 2/A)                               #    ; coefficient de portance ; ligne portante elliptique
""", "écoulement attaché, une seule voile sans mât ; il faut connaître l'incidence et le creux, d'où son usage ici pour comparer seulement", [("incidence", -2, 10, "incidence, au-delà la voile décolle (degrés)")])

PARASITE_ORC = Methode(
    "Traînée à portance nulle de l'ORC", "réglée sur des voiliers réels", f"{ORC}, tables 5.1, 5.4, 5.7 et 5.8, éq. 5.37, p. 36 à 52", _EMPIRIQUE, dict(AWA=_AWA, **_VOILES), """
    S      = S_gv + S_foc + S_spi                                         # m² ; surface de voilure
    CD_gv  = (1 - reglable)*CD_GV(AWA) + reglable*CD_GV_REGLABLE(AWA)     #    ; grand-voile, table 5.1
    CD_spi = (1 - symetrique)*CD_SPI(AWA) + symetrique*CD_SPI_SYM(AWA)    #    ; spi, table 5.8, ou 5.7 s'il est symétrique
    CD0    = (S_gv*CD_gv + S_foc*CD_FOC(AWA) + S_spi*CD_spi) / S          #    ; coefficient de traînée à portance nulle ; frottement et décollement, moyenne pondérée, éq. 5.37
""", "ne dépend pas de la portance ; l'ORC multiplie ensuite la traînée par 1,00 à 1,06 selon le flat (f_cdmult, éq. 5.47), ce qui n'est pas compté ici", [("AWA", 0, 180, "AWA (degrés)")],
    CD_GV=CD_GV, CD_GV_REGLABLE=CD_GV_REGLABLE, CD_FOC=CD_FOC, CD_SPI=CD_SPI, CD_SPI_SYM=CD_SPI_SYM)

VISQUEUSE_ORC = Methode(
    "Traînée visqueuse due à la portance, ORC", "réglée sur des voiliers réels", f"{ORC}, éq. 5.41, tables 5.1, 5.4, 5.7 et 5.8, p. 41 à 54", _EMPIRIQUE, dict(
        **{k: _VOILES[k] for k in ("S_gv", "S_foc", "S_spi", "symetrique")}, CL_gv=("", 1.35, "portance maximale de la grand-voile"), CL_foc=("", 1.45, "portance maximale du foc"), CL_spi=("", 0.0, "portance maximale du spi"),
        CLmax=("", 1.39, "portance maximale de l'ensemble"), CL=_CL), """
    S      = S_gv + S_foc + S_spi                                                                                       # m² ; surface de voilure
    k_spi  = 0.02648 - 0.00009*symetrique                                                                               #    ; 0,02648 pour un spi asymétrique ; 0,02639 pour un symétrique
    k_visq = (0.01379*S_gv*CL_gv**2 + 0.016*S_foc*CL_foc**2 + k_spi*S_spi*CL_spi**2) / (S*max(CLmax**2, 0.001))         #    ; éq. 5.41
    CDv    = k_visq * CL**2                                                                                             #    ; coefficient de traînée visqueuse ; la couche limite s'épaissit quand la voile porte
""")

PROPORTIONS = Methode(
    "Proportions du plan de voilure", "définition", f"{ORC}, éq. 5.3, p. 39, et p. 54", "mesures prises par le VPP sur le contour des voiles, dessiné avec leurs dimensions", dict(
        P=("m", 16.6, "hauteur de la grand-voile, le long du mât"), BAS=("m", 1.0, "du bas du foc au bas de la grand-voile, en hauteur"), I=("m", 16.2, "hauteur du foc ; P + BAS sans foc"),
        LP=("m", 5.4, "largeur du foc, de son écoute à l'étai ; 0 sans foc"), J=("m", 5.1, "du mât au pied de l'étai"), MQW=("m", 4.2, "largeur de la grand-voile au quart de sa hauteur"),
        S_haut=("m²", 26.3, "surface de la grand-voile au-dessus de ce quart")), """
    fraction     = I / (P + BAS)                                          # ; hauteur du foc / hauteur de la grand-voile
    recouvrement = LP / J                                                 # ; largeur du foc / base du triangle avant
    rond         = max(0, (S_haut/(0.375*P*MQW) - 1) / 0.844)             # ; rond de chute : surface en plus d'une grand-voile triangulaire, éq. 5.3
""")

_PLAN = dict(h_voiles=("m", 18.6, "haut des voiles au-dessus de l'eau"), fraction=("", 0.94, "hauteur du foc / hauteur de la grand-voile ; 1 sans foc"),
             recouvrement=("", 1.06, "largeur du foc / base du triangle avant ; 0 sans foc"), rond=("", 0.0, "rond de chute, 0 : grand-voile triangulaire"))
INDUITE_ORC = Methode(
    "Hauteur effective de l'ORC, avec foc", "théorie réglée sur des voiliers réels", f"{ORC}, éq. 5.35, 5.42, 5.43 et 5.45, fig. 5.15, p. 52 à 55",
    "traînée induite d'une ligne portante (théorie) ; sa hauteur effective est un ajustement de l'ORC selon la forme du plan de voilure et l'AWA", dict(AWA=_AWA, S=_S, CL=_CL, **_PLAN), """
    c_plan = 1.1 + 0.08*(rond - 0.2) + 0.5*(0.31*fraction + 0.075*recouvrement - 0.42)         #    ; forme du plan de voilure, éq. 5.42
    h_eff  = c_plan * K_HAUTEUR(AWA) * h_voiles                                                # m  ; plus elle est grande, moins porter coûte de traînée, éq. 5.43 et 5.45
    CDi    = CL**2 * S / (pi*h_eff**2)                                                         #    ; coefficient de traînée induite ; éq. 5.35
""", "le pied des voiles proche du pont ; en ouvrant les voiles, l'étanchéité se perd et la hauteur effective baisse", [("fraction", 0.6, 1, "hauteur du foc / grand-voile"), ("recouvrement", 0, 1.6, "recouvrement du foc")],
    K_HAUTEUR=K_HAUTEUR)
_CALCUL = "calcul de ligne portante, tests/outils/ligne_portante.py"
_PIEDS = (0, 0.02, 0.04, 0.06, 0.08, 0.1, 0.125, 0.15, 0.2, 0.25, 0.3), (0, 0.0005, 0.002, 0.005, 0.01, 0.02, 0.035, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5)
_K, _Z, _C = "Hauteur effective la plus grande / hauteur des voiles", "Hauteur du centre qui la donne / hauteur des voiles", "Ce que coûte un centre placé ailleurs"
K_FERME = Courbe(_PIEDS[0], (1.4142, 1.3842, 1.3497, 1.3181, 1.2867, 1.2558, 1.2178, 1.1801, 1.106, 1.0334, 0.9619), f"{_K}, coques et nacelle fermées", _CALCUL, lisse=True)
Z_FERME = Courbe(_PIEDS[0], (0.4244, 0.4364, 0.4487, 0.4607, 0.4726, 0.4844, 0.499, 0.5136, 0.5426, 0.5714, 0.6001), f"{_Z}, coques et nacelle fermées", _CALCUL, lisse=True)
C_FERME = Courbe(_PIEDS[0], (44.4138, 46.3163, 48.0271, 49.9569, 51.9931, 54.1571, 57.0877, 60.2591, 67.5329, 76.318, 87.0861), f"{_C}, coques et nacelle fermées", _CALCUL, lisse=True)
K_OUVERT = Courbe(_PIEDS[1], (1.4142, 1.247, 1.214, 1.1839, 1.1543, 1.1159, 1.0753, 1.0432, 0.9983, 0.9593, 0.8907, 0.8287, 0.7148, 0.5037), f"{_K}, air libre dessous", _CALCUL, lisse=True)
Z_OUVERT = Courbe(_PIEDS[1], (0.4244, 0.4548, 0.4623, 0.4697, 0.4775, 0.4885, 0.5012, 0.512, 0.5281, 0.543, 0.5708, 0.5974, 0.649, 0.7498), f"{_Z}, air libre dessous", _CALCUL, lisse=True)
C_OUVERT = Courbe(_PIEDS[1], (44.4138, 40.2948, 39.8374, 39.5655, 39.4549, 39.5769, 40.0701, 40.7523, 42.166, 43.8598, 48.0194, 53.266, 67.9178, 129.8365), f"{_C}, air libre dessous", _CALCUL, lisse=True)


def _plafonnee(nom, sous_les_voiles, limite, K, Z, C):
    """La formule de l'ORC, plafonnée par la théorie. Un seul texte pour les deux cas : seules les courbes changent."""
    return Methode(nom, "théorie", f"ligne portante de Prandtl (S2) et son reflet dans l'eau ; {_CALCUL} ; {ORC}, éq. 5.42 et 5.43",
                   f"les voiles sont coupées en tranches ; chacune laisse un tourbillon à chaque bout, et la surface de l'eau les renvoie comme un miroir. {sous_les_voiles} On additionne les vitesses que ces tourbillons donnent à l'air : c'est la traînée induite. "
                   "Puis on cherche la répartition de portance qui la rend la plus petite, pour une portance et une hauteur du centre de voilure données", dict(
        AWA=_AWA, S=_S, CL=_CL, **_PLAN, z_pied=("m", 1.9, "bas des voiles au-dessus de l'eau"), z_centre=("m", 7.5, "centre de voilure au-dessus de l'eau, vrillage compris")), """
    pied   = z_pied/h_voiles                                                             #   ; hauteur du bas des voiles, en part de celle du haut
    ecart  = Z_FERME(pied) - z_centre/h_voiles                                           #   ; de combien le centre de voilure est plus bas que le meilleur
    h_max  = h_voiles * K_FERME(pied) / sqrt(1 + C_FERME(pied)*ecart**2)                 # m ; plafond théorique ; 1,41 × h_voiles si les voiles touchaient l'eau
    c_plan = 1.1 + 0.08*(rond - 0.2) + 0.5*(0.31*fraction + 0.075*recouvrement - 0.42)   #   ; forme du plan de voilure, ORC, éq. 5.42
    h_orc  = c_plan * K_HAUTEUR(AWA) * h_voiles                                          # m ; valeur de l'ORC, qui baisse quand on choque les voiles, éq. 5.43
    h_eff  = min(h_max, h_orc)                                                           # m ; hauteur effective ; la plus petite des deux
    CDi    = CL**2 * S / (pi*h_eff**2)                                                   #   ; coefficient de traînée induite ; ORC, éq. 5.35
""".replace("FERME", K.split("_")[1]), limite, [("z_pied/h_voiles", 0, 0.3, "bas des voiles / haut des voiles"), ("fraction", 0.6, 1, "hauteur du foc / grand-voile")],
                   **{"K_HAUTEUR": K_HAUTEUR, K: globals()[K], Z: globals()[Z], C: globals()[C]})


INDUITE_FERMEE = _plafonnee("Hauteur effective de l'ORC, plafonnée par la théorie", "Coques et nacelle forment une boîte que l'air ne traverse pas, jusqu'au pied des voiles ; sa largeur, 0,35 × la hauteur des voiles, compte très peu.",
                            "toutes les voiles dans un même plan ; coques, nacelle et voiles sans fuite entre elles. Un filet laisse passer de l'air sous le foc : la vérité est entre cette formule et la suivante", "K_FERME", "Z_FERME", "C_FERME")
INDUITE_OUVERTE = _plafonnee("La même, air libre sous les voiles", "Rien n'arrête l'air sous les voiles.",
                             "toutes les voiles dans un même plan. Cas le plus défavorable : ni pont, ni nacelle, ni coque sous les voiles", "K_OUVERT", "Z_OUVERT", "C_OUVERT")
INDUITE_ORC_SPI = Methode(
    "Hauteur effective de l'ORC, avec spi", "théorie réglée sur des voiliers réels", f"{ORC}, éq. 5.35 et 5.44, p. 52 à 54",
    "traînée induite d'une ligne portante (théorie) ; l'ORC prend comme hauteur effective celle des voiles", dict(S=_S, CL=_CL, h_voiles=_PLAN["h_voiles"]), """
    h_eff = h_voiles                              # m ; indépendante de l'AWA et du plan de voilure, éq. 5.44
    CDi   = CL**2 * S / (pi*h_eff**2)             #   ; coefficient de traînée induite ; éq. 5.35
""")

VRILLAGE_ORC = Methode(
    "Fonction de vrillage de l'ORC", "soufflerie", f"{ORC}, éq. 5.40 et fig. 5.14, p. 53",
    "essais en soufflerie de voilures complètes : aplatir les voiles les vrille, et le centre de voilure descend, surtout avec un gréement fractionné", dict(
        flat=_FLAT, fraction=_PLAN["fraction"], recouvrement=_PLAN["recouvrement"]), """
    baisse = (0.5 + 0.902*(1 - fraction)) * (1 - flat) * min(1, (1.5 - recouvrement)/0.6)   # ; part de sa hauteur perdue par le centre de voilure ; éq. 5.40
""", "voiles de près", [("flat", 0.42, 1, "flat")])

TABLE_VOILES = Methode(
    "Table importée", "fichier importé", "ton fichier CSV", "valeurs d'un autre logiciel, lues à l'AWA du bateau, voiles creuses ; en aplatissant, la part de traînée due à la portance change comme dans les formules choisies", dict(
        CL_table=("", 1.3, "portance lue dans la table"), CD_table=("", 0.12, "traînée lue dans la table"), k=("", 0.05, "traînée due à la portance / CL², par les formules"), k_creuses=("", 0.05, "la même, voiles creuses"), flat=_FLAT), """
    CL = flat * CL_table                                       #  ; portance
    CD = CD_table + k*CL**2 - k_creuses*CL_table**2            #  ; traînée
""")

FORCES_VOILES = Methode(
    "Forces des voiles", "théorie", f"définition de CL et CD (S2) ; {ORC}, éq. 5.49 à 5.52, p. 56", "la portance est perpendiculaire au vent apparent, la traînée est dans son sens ; on les projette sur le bateau", dict(
        AWS=("m/s", 8.0, "vent apparent, perpendiculairement au mât"), AWA=_AWA, S=_S, CL=_CL, CD=("", 0.12, "coefficient de traînée, toutes composantes"), rho=("kg/m³", RHO_AIR, "masse volumique de l'air")), """
    q       = 0.5*rho*AWS**2                                            # Pa ; pression dynamique du vent
    L       = q*S*CL                                                    # N  ; portance
    D       = q*S*CD                                                    # N  ; traînée
    F_avant = L*sin(radians(AWA)) - D*cos(radians(AWA))                 # N  ; force vers l'avant ; dans l'axe du bateau
    F_cote  = L*cos(radians(AWA)) + D*sin(radians(AWA))                 # N  ; force vers sous le vent ; perpendiculaire au mât
""")


def contours(v, voilure="foc"):
    """{S_gv, S_foc ou S_spi : sommets (x, z)}, amure en premier, dans le repère du bateau. v : feuille « voiles » de la fiche ; les voiles sans dimensions sont absentes."""
    x, z, P, pente, voiles = v["x"], v["z"], v["P"], tan(radians(v["quete"] or 0)), {}
    if None not in (x, z, P, v["E"]):
        guindant = lambda h: (x - h * P * pente, z + h * P)                                  # point du mât à la hauteur h·P
        chute = [(guindant(h)[0] - v[k], guindant(h)[1]) for h, k in ((0.25, "MQW"), (0.5, "MHW"), (0.75, "MTW"), (0.875, "MUW"), (1, "MHB")) if v[k]]
        voiles["S_gv"] = [guindant(0), (x - v["E"], z), *chute, guindant(1)]
    if voilure == "foc" and None not in (x, z, *(v[k] for k in ("I", "J", "LP", "z_foc", "z_ecoute"))):
        I = v["I"]
        base = v["J"] + (v["z_foc"] + I - z) * pente - (v["avance"] or 0)                    # de l'amure à la tête, qui recule avec le mât incliné
        L = hypot(I, base)                                                                   # longueur de l'étai, de l'amure à la tête
        s = (v["z_ecoute"] - v["z_foc"] + v["LP"] * base / L) * L / I                        # place de l'écoute le long de l'étai, à la distance LP
        voiles["S_foc"] = [(x + v["J"], v["z_foc"]), (x + v["J"] - v["LP"] * I / L - s * base / L, v["z_ecoute"]), (x + v["J"] - base, v["z_foc"] + I)]
    if voilure == "spi" and None not in (x, *(v[k] for k in ("x_spi", "z_spi", "z_tete_spi", "SFL", "SHW"))):
        milieu, zm = v["x_spi"] - v["SFL"] / 2, (v["z_spi"] + v["z_tete_spi"]) / 2
        voiles["S_spi"] = [(v["x_spi"], v["z_spi"]), (v["x_spi"] - v["SFL"], v["z_spi"]), (milieu - v["SHW"] / 2, zm), (x, v["z_tete_spi"]), (milieu + v["SHW"] / 2, zm)]
    return voiles


def aire_et_centre(points):
    """Aire (m²) et centre géométrique (x, z) d'un contour donné par ses sommets, dans l'ordre."""
    aire = cx = cz = 0.0
    for (x0, z0), (x1, z1) in zip(points, points[1:] + points[:1]):
        croise = x0 * z1 - x1 * z0
        aire += croise / 2
        cx += (x0 + x1) * croise
        cz += (z0 + z1) * croise
    return abs(aire), cx / (6 * aire), cz / (6 * aire)


def mesurer(grand_voile, foc=None):
    """Entrées de PROPORTIONS, mesurées sur les contours [(x, z), ...] : amure en premier."""
    (xm, zm), P = grand_voile[0], max(z for _, z in grand_voile) - grand_voile[0][1]
    quart, haut, coupe = zm + P / 4, [], []
    for (x0, z0), (x1, z1) in zip(grand_voile, grand_voile[1:] + grand_voile[:1]):       # on coupe la grand-voile au quart de sa hauteur
        if z0 >= quart:
            haut.append((x0, z0))
        if (z0 < quart) != (z1 < quart):
            coupe.append(x0 + (x1 - x0) * (quart - z0) / (z1 - z0))
            haut.append((coupe[-1], quart))
    m = dict(P=P, BAS=0.0, I=P, LP=0.0, J=1.0, MQW=max(coupe) - min(coupe), S_haut=aire_et_centre(haut)[0])
    if foc:
        (xa, za), (xt, zt) = foc[0], max(foc, key=lambda p: p[1])
        LP = max(abs((x - xa) * (zt - za) - (z - za) * (xt - xa)) for x, z in foc) / hypot(xt - xa, zt - za)
        m.update(BAS=zm - za, I=zt - za, LP=LP, J=xa - xm)
    return m


class Voiles:
    """Une voilure (grand-voile et foc, ou grand-voile et spi) : une force, au centre géométrique des voiles.

    Prendre un ris de facteur r réduit chaque voile vers son point d'amure (S2) : hauteurs x r, surfaces x r².
    """
    nom, famille = "voiles", "vent"
    composantes = {
        "gradient de vent": Composante((GRADIENT_ORC,), "TWS_z", "z"),
        "portance": Composante((PORTANCE_ORC,), "CL", "AWA", (PROFIL_MINCE,), facultative=False),
        "traînée parasite": Composante((PARASITE_ORC,), "CD0", "AWA"),
        "traînée visqueuse": Composante((VISQUEUSE_ORC,), "CDv", "CL"),
        "traînée induite": Composante((INDUITE_ORC, INDUITE_FERMEE, INDUITE_OUVERTE, INDUITE_ORC_SPI), "CDi", "CL"),
        "vrillage": Composante((VRILLAGE_ORC,), "baisse", "flat"),
    }

    def __init__(self, placement, contours, donnees):
        """contours : {S_gv, S_foc ou S_spi : [(x, z), ...]}, amure en premier ; donnees : reglable, symetrique. Les proportions sont mesurées sur les contours."""
        self.placement, self.contours, self.table, self.mesures = placement, contours, None, mesurer(contours["S_gv"], contours.get("S_foc"))
        self.donnees = {"symetrique": 0.0, **donnees, **PROPORTIONS._calcul(**self.mesures)}
        self.parts = {n: (*aire_et_centre(p), p[0]) for n, p in contours.items()}
        self.choix = {t: c.methodes[0] for t, c in self.composantes.items()}
        if "S_spi" in contours:
            self.choix.update({"traînée induite": INDUITE_ORC_SPI, "vrillage": None})

    def importer(self, entete, colonnes):
        """Remplace CL et CD par une table : AWA_deg ; CL ; CD, voiles non aplaties."""
        AWA = colonne(colonnes, "AWA_deg")
        self.table = Courbe(AWA, colonne(colonnes, "CL"), "CL des voiles"), Courbe(AWA, colonne(colonnes, "CD"), "CD des voiles")

    def plan(self, ris):
        """(surfaces, centre de voilure, haut des voiles) avec un ris de facteur « ris »."""
        surfaces = dict(dict.fromkeys(("S_gv", "S_foc", "S_spi"), 0.0), **{n: a * ris**2 for n, (a, *_) in self.parts.items()})
        S = sum(surfaces.values())
        x = sum(surfaces[n] * (ax + ris * (cx - ax)) for n, (_, cx, _, (ax, _)) in self.parts.items()) / S
        z = sum(surfaces[n] * (az + ris * (cz - az)) for n, (_, _, cz, (_, az)) in self.parts.items()) / S
        haut = max(p[0][1] + ris * (max(z for _, z in p) - p[0][1]) for p in self.contours.values())
        return surfaces, (x, 0.0, z), haut

    @property
    def bas(self):
        """Hauteur du bas des voiles, dans leur repère (m)."""
        return min(z for p in self.contours.values() for _, z in p)

    def coefficients(self, AWA, flat, ris=1.0):
        """Ceux des formules, ou de la table importée. AWA en degrés."""
        if not self.table:
            return self.formules(AWA, flat, ris)
        creuses, r = self.formules(AWA, 1.0, ris), self.formules(AWA, flat, ris)
        k, k_creuses = ((x["CDv"] + x["CDi"]) / x["CL"] ** 2 if x["CL"] else 0.0 for x in (r, creuses))
        r.update(TABLE_VOILES(CL_table=self.table[0](AWA), CD_table=self.table[1](AWA), k=k, k_creuses=k_creuses, flat=flat))
        return r

    def formules(self, AWA, flat, ris):
        """CL, CD, la part de chaque composante et la hauteur du centre de voilure, que le vrillage baisse. AWA en degrés."""
        (surfaces, (_, _, z), haut), vrillage = self.plan(ris), self.choix["vrillage"]
        baisse = vrillage(flat=flat, fraction=self.donnees["fraction"], recouvrement=self.donnees["recouvrement"])["baisse"] * (z - self.bas) if vrillage else 0.0
        r = PORTANCE_ORC(AWA=AWA, **surfaces, **{k: self.donnees[k] for k in ("reglable", "symetrique")}, flat=flat)
        connus = dict(self.donnees, **surfaces, **r, AWA=AWA, flat=flat, h_voiles=haut, z_pied=self.bas, z_centre=z - baisse)
        for t, sortie in (("traînée parasite", "CD0"), ("traînée visqueuse", "CDv"), ("traînée induite", "CDi")):
            m = self.choix[t]
            r.update(m(**{n: connus[n] for n in m.entrees}) if m else {sortie: 0.0})
        r.update(CD=r["CD0"] + r["CDv"] + r["CDi"], baisse=baisse, z_centre=z - baisse)
        return r

    def efforts(self, e, bateau):
        repere = bateau.placer(*self.placement)
        surfaces, (x, _, z), haut = self.plan(e.ris)
        PROPORTIONS(**self.mesures)                                              # pour l'affichage ; déjà calculées à la création
        hauteur = repere.point((x, 0.0, z))[2]
        v = vent_apparent(e, hauteur, e.gite)
        r = self.coefficients(v["AWA"], e.flat, e.ris)
        f = FORCES_VOILES(AWS=v["AWS"], AWA=v["AWA"], S=r["S"], CL=r["CL"], CD=r["CD"], rho=RHO_AIR)
        centre, qS = (x, 0.0, r["z_centre"]), f["q"] * r["S"]
        trainees = {"traînée, table importée": (f["D"], "N")} if self.table else {f"traînée {t}": (qS * r[c], "N") for t, c in (("parasite", "CD0"), ("visqueuse", "CDv"), ("induite", "CDi"))}
        alertes = [f"Voiles : AWA de {v['AWA']:.0f}°, hors de la table importée."] if self.table and not self.table[0].contient(v["AWA"]) else []
        yield "voiles", [torseur_dans_route(repere, (f["F_avant"], f["F_cote"], 0.0), point=centre)], dict(
            r, portance=f["L"], trainee=f["D"], AWS=v["AWS"], AWA=v["AWA"], centre=centre, alertes=alertes, connus=dict(self.donnees, **self.mesures, **surfaces, **r, AWA=v["AWA"], flat=e.flat, h_voiles=haut, z_pied=self.bas, TWS=e.TWS, z=hauteur),
            parts={**({"gradient de vent": (v["TWS_z"] / NOEUD, "nds au centre de voilure")} if e.gradient else {}), "portance": (f["L"], "N"), **trainees, **({"vrillage": (-r["baisse"], "m sur le centre de voilure")} if self.choix["vrillage"] else {})})

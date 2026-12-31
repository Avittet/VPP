# -*- coding: utf-8 -*-
"""Coques : une formule par type de résistance (frottement, forme, vagues, gîte, culot, vagues de mer, coque planante), puis dérapage, stabilité et assiette."""
from math import cos, inf, pi

import numpy as np

from .appendices import TIRANT_EFFECTIF
from .frottement import FACTEUR_DE_FORME, ITTC_1957, METHODES, NU, RHO, RUGOSITE
from .methode import Composante, Methode
from .reperes import DEG, G, NOEUD, NU_EAU, RHO_EAU, Torseur, couple_dans_route
from .sources import BEAVER, COURS, DAY, EXCEL, FALTINSEN, FOSSATI, GERRITSMA_1981, HOERNER, KEUNING_1998, KEUNING_2003, KEUNING_2008, KEUNING_2009, MICHELL, ORC, SAVITSKY
from .tables import Courbe, colonne

_V, _G, _GITE = ("m/s", 4.0, "vitesse du bateau"), ("m/s²", G, "pesanteur"), ("degrés", 20.0, "gîte")
_DELFT = "série de Delft : environ 70 maquettes de voiliers, de 1,6 à 2 m, tirées dans un bassin de 145 m"

# ------------------------------------------------------------------------------------------------ série de Delft (monocoques)
_FN = (0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75)
_A = ((-0.0005, 0.0023, -0.0086, -0.0015, 0.0061, 0.0010, 0.0001, 0.0052), (-0.0003, 0.0059, -0.0064, 0.0070, 0.0014, 0.0013, 0.0005, -0.0020),
      (-0.0002, -0.0156, 0.0031, -0.0021, -0.0070, 0.0148, 0.0010, -0.0043), (-0.0009, 0.0016, 0.0337, -0.0285, -0.0367, 0.0218, 0.0015, -0.0172),
      (-0.0026, -0.0567, 0.0446, -0.1091, -0.0707, 0.0914, 0.0021, -0.0078), (-0.0064, -0.4034, -0.1250, 0.0273, -0.1341, 0.3578, 0.0045, 0.1115),
      (-0.0218, -0.5261, -0.2945, 0.2485, -0.2428, 0.6293, 0.0081, 0.2086), (-0.0388, -0.5986, -0.3038, 0.6033, -0.0430, 0.8332, 0.0106, 0.1336),
      (-0.0347, -0.4764, -0.2361, 0.8726, 0.4219, 0.8990, 0.0096, -0.2272), (-0.0361, 0.0037, -0.2960, 0.9661, 0.6123, 0.7534, 0.0100, -0.3352),
      (0.0008, 0.3728, -0.3667, 1.3957, 1.0343, 0.3230, 0.0072, -0.4632), (0.0108, -0.1238, -0.2026, 1.1282, 1.1836, 0.4973, 0.0038, -0.4477),
      (0.1023, 0.7726, 0.5040, 1.7867, 2.1934, -1.5479, -0.0115, -0.0977))
_FN_G = (0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55)
_U = ((-0.0268, -0.0014, -0.0057, 0.0016, -0.0070, -0.0017), (0.6628, -0.0632, -0.0699, 0.0069, 0.0459, -0.0004), (1.6433, -0.2144, -0.1640, 0.0199, -0.0540, -0.0268),
      (-0.8659, -0.0354, 0.2226, 0.0188, -0.5800, -0.1133), (-3.2715, 0.1372, 0.5547, 0.0268, -1.0064, -0.2026), (-0.1976, -0.1480, -0.6593, 0.1862, -0.7489, -0.1648),
      (1.5873, -0.3749, -0.7105, 0.2146, -0.4818, -0.1174))
_GITES_S = (-5, 0, 5, 10, 15, 20, 25, 30, 35)            # la ligne de -5° répète celle de 5° : la courbe est plate à gîte nulle
_S = ((-4.112, 0.054, -0.027, 6.329), (0, 0, 0, 0), (-4.112, 0.054, -0.027, 6.329), (-4.522, -0.132, -0.077, 8.738), (-3.291, -0.389, -0.118, 8.949), (1.850, -1.200, -0.109, 5.364),
      (6.510, -2.305, -0.066, 3.443), (12.334, -3.911, 0.024, 1.767), (14.648, -5.182, 0.102, 3.497))


def _colonnes(nom, x, lignes, titre, source):
    """Une courbe lisse par coefficient du tableau : a0(Fn), a1(Fn)..."""
    return {f"{nom}{j}": Courbe(x, c, f"Coefficient {nom}{j}, {titre}", source, lisse=True) for j, c in enumerate(zip(*lignes))}


FORME = dict(volume=("m³", 6.05, "volume de la coque seule"), Lwl=("m", 11.9, "longueur à la flottaison"), Bwl=("m", 3.18, "largeur à la flottaison"),
             Tc=("m", 0.40, "tirant d'eau de la coque seule"), LCB=("m", 6.468, "centre de carène, compté depuis la perpendiculaire avant"),
             LCF=("m", 6.812, "centre de la surface de flottaison, idem"), Cp=("", 0.56, "coefficient prismatique"), Cm=("", 0.715, "coefficient au maître"),
             Aw=("m²", 26.34, "surface de flottaison"))
_DOMAINE = [("Lwl/Bwl", 2.73, 5.88, "longueur / largeur"), ("Bwl/Tc", 2.46, 19.38, "largeur / tirant d'eau"), ("Lwl/volume**(1/3)", 4.34, 8.5, "longueur / volume^(1/3)"),
            ("100*(LCB/Lwl - 0.5)", 0, 8.2, "recul du centre de carène (% de Lwl)"), ("Cp", 0.52, 0.60, "coefficient prismatique"), ("Cm", 0.65, 0.79, "coefficient au maître")]
_forme = lambda *noms: {n: FORME[n] for n in noms}

SURFACE_DELFT = Methode(
    "Surface mouillée, série de Delft", "calcul sur plans", f"{GERRITSMA_1981}, éq. 1 ; correction de Cm : {COURS} (S2)", "ajustement sur les surfaces des premières maquettes de la série de Delft", _forme("volume", "Lwl", "Bwl", "Tc", "Cm"), """
    S0 = (1.97 + 0.171*Bwl/Tc) * (0.65/Cm)**(1/3) * sqrt(volume*Lwl)      # m² ; surface mouillée de la coque seule, droite
""", "forme de voilier voisine de celles de la série", [("Bwl/Tc", 2.46, 19.38, "largeur / tirant d'eau")])

VAGUES_DELFT = Methode(
    "Série de Delft", "bassin de carène", f"{KEUNING_2008} ; {FOSSATI}, éq. 2.23 et table 2.5, p. 24", f"{_DELFT}, coque nue et droite ; à la résistance mesurée on retire le frottement ITTC, et un polynôme est ajusté sur le reste", dict(V=_V, **FORME, g=_G, rho=RHO), """
    Fn = V / sqrt(g*Lwl)                                                                                           #   ; nombre de Froude
    f  = a1(Fn)*LCB/Lwl + a2(Fn)*Cp + a3(Fn)*volume**(2/3)/Aw + a4(Fn)*Bwl/Lwl + a5(Fn)*LCB/LCF + a6(Fn)*Bwl/Tc + a7(Fn)*Cm   # ; forme de la coque
    c  = a0(Fn) + f * volume**(1/3)/Lwl                                                                            #   ; résistance / poids
    R  = volume*rho*g * c * min(1, (Fn/0.15)**4)                                                                   # N ; résistance de vagues ; ramenée à zéro sous Froude 0,15
""", "voilier monocoque, eau plate, coque droite et sans appendices ; contient aussi la résistance de forme, puisqu'on n'a retiré que le frottement, et l'effet de l'assiette que prenaient les maquettes, libres de tanguer", [("Fn", 0, 0.75, "nombre de Froude"), *_DOMAINE],
    **_colonnes("a", _FN, _A, "selon le nombre de Froude", f"{FOSSATI}, table 2.5"))

GITE_DELFT = Methode(
    "Série de Delft, coque gîtée", "bassin de carène", f"{KEUNING_1998} ; {FOSSATI}, éq. 2.26 et 2.27, p. 29 ; coefficients : {EXCEL}, d'après Larsson", "mêmes maquettes tirées à 20° de gîte, avec en plus l'assiette que donne la poussée des voiles (Fossati, p. 23) ; l'exposant 1,7 vient d'essais à d'autres gîtes sur une partie de la série", dict(
        V=_V, gite=_GITE, S0=("m²", 28.2, "surface mouillée, coque droite"), **_forme("volume", "Lwl", "Bwl", "Tc", "LCB", "Cm"), g=_G, rho=RHO), """
    Fn  = V / sqrt(g*Lwl)                                                                            #    ; nombre de Froude
    x   = 100*(0.5 - LCB/Lwl)                                                                        # %  ; centre de carène devant le milieu
    c20 = 0.001*(u0(Fn) + u1(Fn)*Lwl/Bwl + u2(Fn)*Bwl/Tc + u3(Fn)*(Bwl/Tc)**2 + u4(Fn)*x + u5(Fn)*x**2)   # ; vagues en plus à 20° / poids
    R   = volume*rho*g * c20 * 6*radians(abs(gite))**1.7 * min(1, (Fn/0.25)**4)                      # N  ; résistance de vagues en plus, due à la gîte
    Sm  = S0 * (1 + 0.01*(s0(abs(gite)) + s1(abs(gite))*Bwl/Tc + s2(abs(gite))*(Bwl/Tc)**2 + s3(abs(gite))*Cm))   # m² ; surface mouillée gîtée, qui sert au frottement
""", "voilier monocoque, eau plate", [("Fn", 0, 0.55, "nombre de Froude"), ("abs(gite)", 0, 35, "gîte (degrés)")],
    **_colonnes("u", _FN_G, _U, "selon le nombre de Froude", EXCEL), **_colonnes("s", _GITES_S, _S, "selon la gîte", EXCEL))

# ------------------------------------------------------------------------------------------------ autres résistances
VAGUES_MICHELL = Methode(
    "Michell, coque de Wigley", "théorie", f"{MICHELL} ; {FALTINSEN}, éq. 4.38 et 4.42, p. 111-112 (S3)",
    "on remplace la coque par des sources posées sur son plan de symétrie et on additionne l'énergie des vagues de chaque direction θ ; ici pour une coque mathématique de mêmes dimensions, y = B/2·(1 − (2x/L)²)·(1 − (z/T)²)", dict(
        V=("m/s", 6.0, "vitesse du bateau"), Lwl=("m", 14.3, "longueur à la flottaison"), Bwl=("m", 1.3, "largeur à la flottaison"), Tc=("m", 0.60, "tirant d'eau de la coque seule"), g=_G, rho=RHO), """
    k0 = g/V**2                                                                                           # 1/m ; nombre d'onde des vagues qui suivent le bateau
    a(theta) = k0/cos(theta)                                                                              # 1/m ; le long de la coque
    p(theta) = k0/cos(theta)**2                                                                           # 1/m ; en profondeur
    X(theta) = 2*sin(a(theta)*Lwl/2)/a(theta)**2 - Lwl*cos(a(theta)*Lwl/2)/a(theta)                       # m²  ; ∫ x·sin(a·x) dx sur la longueur : effet de l'étrave et de l'arrière
    Z(theta) = 1/p(theta) - 2*(1 - exp(-p(theta)*Tc)*(1 + p(theta)*Tc))/(p(theta)**3*Tc**2)               # m   ; ∫ (1 − (z/T)²)·exp(p·z) dz sur le tirant d'eau : la profondeur amortit
    J(theta) = 4*Bwl/Lwl**2 * X(theta)*Z(theta)                                                           # m²  ; pente de la coque × ces deux effets
    R = 4*rho*g**2/(pi*V**2) * integrale(J(theta)**2/cos(theta)**3, theta, 0, pi/2)                       # N   ; résistance de vagues ; énergie des vagues de toutes les directions
""", "coque mince, qui ne s'enfonce ni ne se cabre, eau sans viscosité, tableau arrière hors de l'eau ; ni forme ni frottement", [("Lwl/Bwl", 7, inf, "longueur / largeur (coque mince : ordre de grandeur)"), ("V/sqrt(g*Lwl)", 0.2, 3, "nombre de Froude")])

CULOT = Methode(
    "Culot de Hoerner, ORC", "soufflerie", f"{HOERNER} ; {ORC}, éq. 6.63, p. 74", "traînée mesurée derrière des fuselages à l'arrière tronqué ; l'ORC l'applique au tableau immergé", dict(
        V=_V, Lwl=FORME["Lwl"], Sm=("m²", 28.2, "surface mouillée"), Cf=("", 0.0023, "coefficient de frottement"), A_maitre=("m²", 0.91, "maître-couple immergé"),
        A_tableau=("m²", 0.08, "partie immergée du tableau"), g=_G, rho=RHO), """
    Fn = V / sqrt(g*Lwl)                                                        #   ; nombre de Froude
    t  = min(1, max(0, (Fn - 0.35)/0.10))                                       #   ; l'eau se détache du tableau entre Froude 0,35 et 0,45 (S2)
    CD = 0.029 * (A_tableau/A_maitre)**1.5 / sqrt(max(Sm*Cf/A_maitre, 1e-9))    #   ; coefficient de culot, rapporté au maître-couple
    R  = t**2*(3 - 2*t) * 0.5*rho*V**2 * A_maitre * CD                          # N ; traînée de culot
""", "corps allongé dans un fluide sans surface libre ; tableau immergé à l'arrêt", [("A_tableau/A_maitre", 0, 1, "tableau / maître-couple")])

_TWS = (0, 6, 8, 10, 12, 14, 16, 18, 20)
_ENERGIE = {n: Courbe(_TWS, y, f"Énergie des vagues selon le TWS (nds), bateau de {n[-2:]} pieds", f"{ORC}, fig. 6.13, p. 75 ; point (0 ; 0) ajouté") for n, y in (
    ("ENERGIE_25", (0, 1.063, 2.866, 6.108, 9.975, 13.462, 15.981, 17.999, 20.0)), ("ENERGIE_45", (0, 0.483, 1.698, 4.200, 7.481, 11.046, 14.063, 16.199, 18.0)),
    ("ENERGIE_75", (0, 0.193, 1.061, 3.054, 6.096, 9.389, 12.305, 14.399, 16.0)))}
VAGUES_DE_MER = Methode(
    "Résistance ajoutée par la mer, ORC", "mesures en mer et calcul", f"{ORC}, § 6.8, éq. 6.66 à 6.74, p. 74 à 76", "mer mesurée par une bouée pendant des régates (US Sailing) ; tangage et résistance calculés pour une famille de carènes face aux vagues, puis réduits de 1999 à 2020 d'après l'avis des coureurs", dict(
        V=_V, TWS=("m/s", 6.17, "vent réel à 10 m"), TWA=("degrés", 45.0, "angle du vent réel, pris aussi comme celui des vagues"), **_forme("Lwl", "Bwl", "Tc"), GYR=("", 0.25, "rayon de giration en tangage / longueur : 0,25 pour un croiseur courant"), g=_G, rho=RHO), """
    n  = TWS/0.5144                                                                                          # nds   ; vent réel
    Lp = Lwl/0.3048                                                                                          # pieds ; longueur
    E  = ENERGIE_25(n) + min(max((Lp - 25)/20, 0), 1)*(ENERGIE_45(n) - ENERGIE_25(n)) + min(max((Lp - 45)/30, 0), 1)*(ENERGIE_75(n) - ENERGIE_45(n))   # pieds² ; énergie des vagues
    Fn = V / sqrt(g*Lwl)                                                                                     #       ; nombre de Froude
    f  = max(0.00146 + 0.00191*(Fn - 0.325) + 0.010395*(GYR - 0.25) + (5.23**(-Lwl/Bwl) - 5.23**(-3.327))/8.494 + 0.000166*(Bwl/Tc - 4.443), 0)   # ; forme du bateau, éq. 6.69 à 6.73
    R  = 0.64 * 2*rho*g*Lwl * 0.3048**2*E * 0.55 * max(cos(radians(TWA)), 0)/cos(radians(40)) * (1 + 0.5059*log10(Lp/30)) * f   # N ; résistance ajoutée par les vagues de mer ; éq. 6.66
""", "mer du vent, de période 5 s ; nulle au portant : le surf n'est pas compté ; l'ORC ne donne pas ses unités, prises ici en pieds parce qu'elles donnent une mer plausible", [
        ("n", 6, 20, "TWS (nds)"), ("Lp", 25, 75, "longueur (pieds)"), ("Lwl/Bwl", 2.77, 4.16, "longueur / largeur"), ("GYR", 0.2, 0.32, "rayon de giration / longueur")], **_ENERGIE)

COQUE_PLANANTE = Methode(
    "Savitsky", "bassin de carène", f"{SAVITSKY} ; {FALTINSEN}, éq. 9.4 à 9.7, p. 349 à 361", "lois ajustées par Savitsky sur de très nombreux essais de carènes prismatiques planantes ; la place du centre de gravité donne la longueur mouillée, le poids donne l'assiette", dict(
        V=("m/s", 5.0, "vitesse du bateau"), masse=("kg", 165.0, "masse du bateau"), B=("m", 1.1, "largeur au bouchain"), lcg=("m", 1.3, "distance du tableau au centre de gravité"),
        beta=("degrés", 10.0, "relevé de varangue : pente du V de la carène"), g=_G, nu=NU, rho=RHO), """
    Cv  = V / sqrt(g*B)                                                                      #        ; nombre de Froude sur la largeur
    lam = solution(lcg/(lam*B), 0.75 - 1/(5.21*Cv**2/lam**2 + 2.39), 0.01, 100)              #        ; longueur mouillée / largeur : la poussée passe par le centre de gravité, éq. 9.7
    CLb = masse*g / (0.5*rho*V**2*B**2)                                                      #        ; portance nécessaire : l'eau porte tout le poids
    CL0 = solution(CLb, CL0 - 0.0065*beta*CL0**0.6, 0.000001, 10000)                         #        ; portance d'une plaque plane équivalente, éq. 9.4
    tau = min((CL0 / (0.0120*lam**0.5 + 0.0055*lam**2.5/Cv**2))**(1/1.1), 30)                # degrés ; assiette, éq. 9.5 ; limitée à 30° pour que le calcul reste possible
    Rp  = masse*g*tan(radians(tau))                                                          # N      ; pression : le poids sur une pente, éq. 9.6
    Rn  = max(V*lam*B/nu, 1e4)                                                               #        ; nombre de Reynolds
    Rf  = 0.5*rho*V**2 * lam*B**2/cos(radians(beta)) * 0.075/(log10(Rn) - 2)**2              # N      ; frottement sur la surface mouillée
    R   = Rp + Rf                                                                            # N      ; résistance totale de la carène
""", "carène en V constant, à bouchains vifs, sans gîte ni vagues ; déjaugée : Froude au-dessus de 1 à 1,2 (Faltinsen, p. 342)", [("Cv", 0.6, 13, "Froude sur la largeur"), ("tau", 2, 15, "assiette (degrés)"), ("lam", 0, 4, "longueur mouillée / largeur")])

# ------------------------------------------------------------------------------------------------ dérapage : portance et lacet
CORPS_ELANCE = Methode(
    "Corps élancé", "théorie", f"{FALTINSEN}, éq. 10.23, p. 397-398 (S2)", "la coque dévie l'eau tranche après tranche ; si sa section reste grande jusqu'au tableau, tout l'effort se fait à l'étrave", dict(
        V=("m/s", 5.88, "vitesse du bateau"), derapage=("degrés", 5.05, "angle entre la coque et la route"), T=("m", 0.80, "tirant d'eau de la coque"), rho=RHO), """
    L = 0.5*rho*V**2 * pi*T**2 * radians(derapage)       # N ; portance ; appliquée à l'étrave, perpendiculaire à la coque
    D = L * radians(derapage)                            # N ; sa traînée induite
""", "coque longue et étroite, petits angles", [("abs(derapage)", 0, 10, "dérapage (degrés)")])

LACET_KEUNING = Methode(
    "Keuning et Vermeulen", "bassin de carène et théorie", f"{KEUNING_2003} et {KEUNING_2009}, d'après {DAY}, éq. 13 et 14", "théorie du corps élancé (couple de Munk) ; un coefficient de section remplace le calcul de l'eau entraînée, et la méthode est réglée sur les couples mesurés de la série de Delft", dict(
        V=_V, derive=("degrés", 5.0, "angle de dérive"), gite=_GITE, I0=("m³", 0.926, "intégrale de h²·C sur la longueur, coque droite : h tirant d'eau local, C coefficient de section"), rho=RHO), """
    I = I0 * (1 + 0.00966*abs(gite) + 0.00134*gite**2)              # m³  ; effet de la gîte, calculé par Day sur les sections du Laser
    N = pi/2 * rho*V**2 * radians(derive) * I                       # N·m ; couple qui fait lofer
""", "monocoque, petits angles", [("abs(derive)", 0, 10, "dérive (degrés)"), ("abs(gite)", 0, 25, "gîte (degrés)")])
LACET_SIMPLE = Methode(
    "Formule du cours, sans plan de formes", "essais de manœuvre de navires", f"{COURS}, manœuvrabilité, p. 22", "même forme que les coefficients de manœuvre de Clarke, Gedling et Hine (RINA, 1983), ajustés sur des essais de maquettes de navires ; le cours ne cite pas son origine", dict(
        V=_V, derive=("degrés", 5.0, "angle de dérive"), **_forme("Lwl", "Tc"), rho=RHO), """
    N = pi * 0.5*rho*V**2 * Tc**2 * Lwl * radians(derive) * (0.5 + 2.4*Tc/Lwl)      # N·m ; couple qui fait lofer
""", "coque droite, petits angles ; ajustée pour des navires, pas pour des voiliers", [("abs(derive)", 0, 10, "dérive (degrés)")])

# ------------------------------------------------------------------------------------------------ stabilité
STABILITE_DELFT = Methode(
    "Bras de redressement de Delft", "calcul sur plans", f"annexe du cours (S2) ; {GERRITSMA_1981}", "ajustement sur les courbes de stabilité calculées pour les carènes de la série de Delft", dict(
        gite=_GITE, KG=("m", 0.80, "hauteur du centre de gravité au-dessus du bas de la coque"), Cwp=("", 0.696, "Aw / (Lwl · Bwl)"), **_forme("volume", "Lwl", "Bwl", "Tc")), """
    KB = 0.664*Tc                                                              # m   ; hauteur du centre de carène
    BM = Cwp**2/11.7 * Lwl*Bwl**3/volume                                       # m   ; rayon métacentrique
    GM = KB + BM - KG                                                          # m   ; hauteur métacentrique
    a  = radians(gite)                                                         # rad ; gîte
    GZ = GM*sin(a) + Lwl*(0.0636 - 0.0196*Bwl/Tc) * a*abs(a)                   # m   ; bras de redressement
""", "voilier monocoque à l'arrêt", [("abs(gite)", 0, 30, "gîte (degrés)")])
REDRESSEMENT_MULTICOQUE = Methode(
    "Coque au vent à fleur d'eau", "théorie", "S2 : catamaran", "géométrie : la coque au vent sort de l'eau quand elle est montée d'un tirant d'eau ; tout le poids est alors porté par l'autre", dict(
        entraxe=("m", 5.58, "distance entre les axes des coques"), T=("m", 0.97, "tirant d'eau d'une coque qui porte tout le poids"), z_G=("m", 1.45, "hauteur du centre de gravité au-dessus de l'eau"),
        z_B=("m", -0.45, "hauteur du centre de carène, négative sous l'eau")), """
    gite_vol = degrees(atan2(T, sqrt(entraxe**2 - T**2)))                                      # degrés ; gîte quand la coque au vent quitte l'eau ; sinus = T / entraxe
    bras     = entraxe/2*cos(radians(gite_vol)) - (z_G - z_B)*sin(radians(gite_vol))           # m      ; bras de redressement ; distance horizontale entre le poids et la poussée
""", "deux coques identiques, assiette nulle", [("T/entraxe", 0, 0.3, "tirant d'eau / entraxe")])
COURBE_GZ = Methode("Courbe donnée", "valeur donnée", "ta fiche, feuille « stabilite » ; onglet Coques", "bras de redressement calculé sur la coque en 3D, ou mesuré par un essai de gîte", dict(
    GZ_fiche=("m", 0.73, "bras lu sur la courbe à cette gîte"), gite=_GITE, ecart=("m", 0.0, "centre de gravité du bateau, moins celui pour lequel la courbe est tracée (hauteurs) ; 0 : courbe du bateau")), """
    GZ = GZ_fiche - ecart*sin(radians(gite))       # m ; bras de redressement ; un centre de gravité plus haut le réduit
""")
REDRESSEMENT = Methode("Moment de redressement", "théorie", "S1", "poids × distance horizontale entre le poids et la poussée de l'eau", dict(
    masse=("kg", 6500.0, "masse du bateau"), bras=("m", 0.73, "bras de redressement à cette gîte ; multicoque : part utilisée × bras maximal"), g=_G), """
    Mx = masse*g*bras       # N·m ; moment qui redresse le bateau
""")
ASSIETTE = Methode("Rappel en assiette", "théorie", "hydrostatique (S1)", "quand l'étrave monte, l'arrière s'enfonce : la poussée recule et ramène le bateau ; plus la flottaison est longue, plus elle recule", dict(
    poids=("kg", 6500.0, "part de la masse du bateau que cette coque porte"), charge=("kg", 6500.0, "ce qu'elle porte vraiment : moins si un foil soulève le bateau, plus si les voiles appuient"),
    I_L=("m⁴", 187.0, "inertie de la flottaison dans le sens de la longueur, autour de son centre"), assiette=("degrés", -0.5, "assiette, positive si l'étrave monte"),
    x_G=("m", 5.43, "x du centre de gravité"), x_B=("m", 5.43, "x du centre de carène, assiette nulle"), z_G=("m", 0.4, "hauteur du centre de gravité"), z_B=("m", -0.18, "hauteur du centre de carène, négative sous l'eau"),
    g=_G, rho=RHO), """
    BM    = rho*I_L/charge                                                                       # m   ; rayon métacentrique longitudinal ; inertie / volume sous l'eau
    recul = BM*sin(radians(assiette))                                                            # m   ; recul de la poussée quand l'étrave monte
    bras  = (x_G - x_B)*cos(radians(assiette)) - (z_G - z_B)*sin(radians(assiette)) + recul      # m   ; distance horizontale entre le poids et la poussée
    My    = poids*g*bras                                                                         # N·m ; moment ; positif, il enfonce l'étrave
""", "petits angles ; la vague que fait la coque et la gîte ne changent pas son assiette ; cette assiette ne change pas la résistance de la coque, car celle de Delft la contient déjà", [("abs(assiette)", 0, 5, "assiette (degrés)")])
EFFET_ASSIETTE = Methode(
    "Coque inclinée, Michell", "théorie", f"{MICHELL} ; ta fiche, cases « par degré d'étrave enfoncée »", "les vagues et le tableau sont recalculés sur la coque en 3D, basculée d'un demi-degré dans chaque sens ; entre les deux, l'effet est pris proportionnel à l'assiette", dict(
        assiette=("degrés", -0.7, "assiette, positive si l'étrave monte"), k_vagues=("%", 21.0, "ce que les vagues gagnent par degré d'étrave enfoncée"), k_tableau=("%", 70.0, "ce que le tableau immergé perd par degré d'étrave enfoncée"),
        R_vagues=("N", 1690.0, "résistance de vagues, sans assiette"), R_culot=("N", 360.0, "résistance de culot, sans assiette")), """
    dR_vagues = R_vagues * max(-k_vagues/100*assiette, -1)                       # N ; vagues en plus quand l'étrave s'enfonce
    dR_culot  = R_culot * (max(1 + k_tableau/100*assiette, 0)**1.5 - 1)          # N ; culot en moins, car le tableau sort de l'eau ; il varie comme l'aire du tableau à la puissance 1,5
    R         = dR_vagues + dR_culot                                             # N ; les deux ensemble
""", "petites assiettes ; la surface mouillée change peu et n'est pas corrigée. La série de Delft, elle, contient déjà l'effet de l'assiette", [("abs(assiette)", 0, 1.5, "assiette (degrés)")])
TABLE_VAGUES = Methode("Michell, vraies formes", "théorie", f"{MICHELL} ; ta fiche, feuille « vagues »", "théorie de Michell appliquée à l'avance à la coque en 3D, pour plusieurs charges ; le VPP interpole selon la vitesse et la charge portée", dict(
    R_table=("N", 865.0, "résistance de vagues lue dans la table"), part=("", 1.0, "1, ou moins quand la coque est moins chargée que dans la table")), """
    R = part*R_table        # N ; résistance de vagues
""", "coque mince, eau sans viscosité ; ni forme ni frottement")
TABLE_IMPORTEE = Methode("Table importée", "fichier importé", "ton fichier CSV", "résistance de vagues d'un autre logiciel, lue à la vitesse du bateau", dict(R_table=TABLE_VAGUES.entrees["R_table"], part=TABLE_VAGUES.entrees["part"]), """
    R = part*R_table        # N ; résistance de vagues
""")


COQUE_SOULAGEE = Methode("Coque soulagée", "théorie", f"définition de la surface de flottaison ; à 2 % près sur les surfaces mouillées de la coque de Moth de {BEAVER}, p. 4, de 25 à 100 % du poids", "un foil qui porte une partie du poids fait remonter la coque ; ses sections gardent leur forme en s'amenuisant, sa longueur ne change pas", dict(
    part=("", 0.7, "ce que porte la coque / poids du bateau"), **_forme("volume", "Bwl", "Tc", "Aw")), """
    n   = Aw*Tc/volume                          #   ; le volume varie comme le tirant d'eau à la puissance n : sa dérivée est la surface de flottaison
    k_T = part**(1/n)                           #   ; tirant d'eau / tirant d'eau à l'arrêt
    k_B = k_T**(n - 1)                          #   ; largeur / largeur à l'arrêt
    k_S = (Bwl*k_B + 2*Tc*k_T)/(Bwl + 2*Tc)     #   ; surface mouillée / surface mouillée à l'arrêt
""", "monocoque ; centre de carène et longueur inchangés", [("part", 0.25, 1.1, "part du poids portée par la coque")])


def moment_importe(colonnes, charge):
    """Courbe vitesse (nds) -> moment d'assiette (N·m) par kg porté, ou None sans colonne My_Nm. Positif, il enfonce l'étrave."""
    return Courbe(colonne(colonnes, "vitesse_nds"), [m / charge for m in colonnes["My_Nm"]], "Moment d'assiette, table importée") if "My_Nm" in colonnes else None


def integrale_sections(x, h, c):
    """Intégrale I0 (m³) de la méthode de Keuning et Vermeulen : h² · C, avec C = 3,33 c² - 3,05 c + 1,39.

    x abscisses (m), h tirant d'eau local de la coque (m), c remplissage de la section immergée : aire / (largeur · tirant d'eau).
    """
    x, h, c = (np.asarray(v, float) for v in (x, h, c))
    y = h**2 * (3.33 * c**2 - 3.05 * c + 1.39)
    return float(np.sum((y[1:] + y[:-1]) / 2 * np.abs(np.diff(x))))


def integrale_estimee(Lwl, Tc, Cm):
    """Même intégrale sans plan de formes : ligne de quille parabolique, remplissage constant égal à Cm."""
    x = np.linspace(-Lwl / 2, Lwl / 2, 101)
    return integrale_sections(x, Tc * (1 - (2 * x / Lwl) ** 2), np.full_like(x, Cm))


def michell(x, z, y, V, n_theta=400):
    """Résistance de vagues (N) d'une coque mince, théorie de Michell. Faltinsen 2005, éq. 4.38 et 4.42 (S3).

    x (m, vers l'avant), z (m, 0 à la flottaison, négatif dessous) : grille régulière ; y[i, j] demi-largeur en x[i], z[j] (m) ; V en m/s.
        R = (π/2) · ρ · V² · ∫ |A(θ)|² · cos³θ dθ,  θ de -π/2 à π/2
        A(θ) = (2/π) · (g/V²) / cos³θ · ∬ ∂y/∂x · exp(g·z / (V²·cos²θ)) · exp(i·g·x / (V²·cosθ)) dz dx
    """
    noeuds, poids = np.polynomial.legendre.leggauss(n_theta)
    borne = pi / 2 - 0.02
    theta, w = borne / 2 * (noeuds + 1), borne / 2 * poids                     # l'intégrande est paire : on double
    nu, s = G / V**2, 1 / np.cos(theta)
    pente = np.diff(y, axis=0) / np.diff(x)[:, None]                           # ∂y/∂x au milieu de chaque intervalle
    xm, dx = (x[1:] + x[:-1]) / 2, np.diff(x)
    zm, dz = (z[1:] + z[:-1]) / 2, np.abs(np.diff(z))
    pente = (pente[:, 1:] + pente[:, :-1]) / 2
    sur_z = (np.exp(nu * np.outer(s**2, zm)) * dz) @ pente.T                   # θ x abscisses
    A = 2 / pi * nu * s**3 * np.sum(sur_z * np.exp(1j * nu * np.outer(s, xm)) * dx, axis=1)
    return float(pi / 2 * RHO_EAU * V**2 * 2 * np.sum(w * np.abs(A) ** 2 * np.cos(theta) ** 3))


# ------------------------------------------------------------------------------------------------ éléments
EN_L_AIR = dict(charge=0.0, portance=0.0, trainee=0.0, lacet=0.0, resistances={}, alertes=[], connus={}, parts={})          # une coque, quand le bateau vole : aucun effort


class CoqueMulticoque:
    """Une coque de multicoque : la méthode de S2. Origine de son repère : tableau arrière, à la flottaison, dans son axe.

    Ses dimensions dépendent de la charge qu'elle porte : tirant d'eau, surface mouillée, maître-couple, tableau, place de la carène.
    """
    famille = "eau"
    composantes = {
        "frottement": Composante(METHODES, "R", "V"),
        "rugosité": Composante((RUGOSITE,), "R", "ks"),
        "forme": Composante((FACTEUR_DE_FORME,), "R", "k"),
        "vagues": Composante((TABLE_VAGUES, VAGUES_MICHELL), "R", "V"),
        "culot": Composante((CULOT,), "R", "V"),
        "effet de l'assiette": Composante((EFFET_ASSIETTE,), "R", "assiette"),
        "vagues de mer": Composante((VAGUES_DE_MER,), "R", "TWS"),
        "dérapage": Composante((CORPS_ELANCE,), "L", "derapage"),
        "assiette": Composante((ASSIETTE,), "My", "assiette"),
    }

    def __init__(self, nom, placement, longueur, facteur_forme, x_etrave, z_portance, charges, vagues=None, gravite=(0.0, 0.0), ks=0.0, GYR=0.25, k_vagues=None, k_tableau=None):
        """charges : [dict(charge, T, S, A_maitre, A_tableau, x_carene, I_L)], par charge croissante ; vagues : {charge : Courbe}, ou None sans calcul sur les vraies formes ;
        gravite : x et z du centre de gravité du bateau (m) ; ks : rugosité (µm) ; k_vagues, k_tableau : effet de l'assiette (% par degré d'étrave enfoncée), None s'il n'est pas connu."""
        self.gravite, self.moment, self.ks, self.GYR, self.k_assiette = gravite, None, ks, GYR, None if k_vagues is None else dict(k_vagues=k_vagues, k_tableau=k_tableau or 0.0)
        self.nom, self.placement, self.L, self.k, self.x_etrave, self.z_portance = nom, placement, longueur, facteur_forme, x_etrave, z_portance
        self.charges, self.vagues, self.table = [float(c["charge"]) for c in charges], vagues, None
        if not vagues:
            self.composantes = {**self.composantes, "vagues": Composante((VAGUES_MICHELL,), "R", "V")}
        self.choix = {t: c.methodes[0] for t, c in self.composantes.items()}
        self.choix.update({t: None for t, voulue in (("rugosité", ks), ("effet de l'assiette", self.k_assiette), ("vagues de mer", False)) if not voulue})
        self.donnees = {n: Courbe(self.charges, [c[n] for c in charges], n) if len(charges) > 1 else (lambda _, v=charges[0][n]: v) for n in ("T", "S", "A_maitre", "A_tableau", "x_carene", "I_L")}

    def remarques(self):
        """{composante : ce qu'il faut savoir avant de la compter ou non}, affiché à côté du menu."""
        return {"rugosité": "" if self.ks else "remplis d'abord la case « rugosité »", "effet de l'assiette": "" if self.k_assiette else "remplis d'abord ses deux cases, ou mesure la coque en 3D",
                "vagues de mer": "" if self.choix["vagues de mer"] else "sans elle, le VPP suppose une eau plate"}

    def forme(self, charge):
        """Dimensions de la carène pour une charge (kg). Sous la plus petite charge du tableau, « part » réduit les efforts en proportion."""
        w = max(charge, self.charges[0]) if len(self.charges) > 1 else self.charges[0]
        return {n: f(w) for n, f in self.donnees.items()}, 1.0 if len(self.charges) == 1 else max(0.0, min(1.0, charge / self.charges[0]))

    def importer(self, entete, colonnes):
        """vitesse_nds, puis R_vagues_N, qui remplace la résistance de vagues, ou My_Nm, le moment d'assiette de la vague du bateau, ou les deux ; pour la charge charge_kg
        de l'en-tête. Les autres charges suivent en proportion."""
        if "charge_kg" not in entete:
            raise ValueError("L'en-tête doit donner charge_kg, le poids porté par la coque dans le calcul.")
        w = float(entete["charge_kg"].replace(",", "."))
        self.moment = moment_importe(colonnes, w)
        if "R_vagues_N" in colonnes or not self.moment:
            importee = Courbe(colonne(colonnes, "vitesse_nds"), colonne(colonnes, "R_vagues_N"), "Vagues, table importée")
            self.vagues, self.table = {c: Courbe(importee.x, [r * c / w for r in importee.y], importee.nom) for c in self.charges}, importee

    def resistance_vagues(self, V, charge):
        """Lue dans la table de la fiche ou importée, à la vitesse V (m/s) et pour cette charge (kg)."""
        c = self.charges
        if len(c) == 1:
            return self.vagues[c[0]](V / NOEUD)
        w = min(max(charge, c[0]), c[-1])
        i = min(max(sum(x <= w for x in c) - 1, 0), len(c) - 2)
        t = (w - c[i]) / (c[i + 1] - c[i])
        return (1 - t) * self.vagues[c[i]](V / NOEUD) + t * self.vagues[c[i + 1]](V / NOEUD)

    def rappel(self, assiette, charge, poids=0.0):
        """Entrées de la formule ASSIETTE pour cette assiette (rad), ce que porte la coque et sa part du poids (kg)."""
        f = self.forme(charge)[0]
        return dict(poids=poids, charge=max(charge, self.charges[0]), I_L=f["I_L"], assiette=assiette / DEG, x_G=self.gravite[0], x_B=f["x_carene"], z_G=self.gravite[1], z_B=self.z_portance, g=G, rho=RHO_EAU)

    def centre_de_carene(self, bateau, charge=None, assiette=0.0):
        charge = charge if charge is not None else self.charges[-1]
        return bateau.placer(*self.placement).point((self.forme(charge)[0]["x_carene"] - ASSIETTE._calcul(**self.rappel(assiette, charge))["recul"], 0.0, self.z_portance))

    def largeur(self, forme):
        """Largeur d'une coque de Wigley de même maître-couple et de même tirant d'eau (m)."""
        return forme["A_maitre"] / (2 / 3 * forme["T"])

    def efforts(self, e, bateau, charge, poids):
        """charge : ce que la coque porte (kg) ; poids : la même chose sans les forces verticales des autres éléments."""
        if e.vol:
            yield self.nom, [], EN_L_AIR
            return
        repere, (f, part), V, choix, parts = bateau.placer(*self.placement), self.forme(charge), e.vitesse, self.choix, {}
        S, Rf = f["S"], None
        if choix["frottement"]:
            Rf = choix["frottement"](V=V, L=self.L, Sm=S, nu=NU_EAU, rho=RHO_EAU)
            parts["frottement"] = part * Rf["R"]
        if choix["rugosité"] and Rf:
            parts["rugosité"] = part * RUGOSITE(ks=self.ks, V=V, L=self.L, Rf=Rf["R"], nu=NU_EAU)["R"]
        if choix["forme"] and Rf:
            parts["forme"] = part * FACTEUR_DE_FORME(k=self.k, Rf=Rf["R"])["R"]
        if self.table or choix["vagues"] is TABLE_VAGUES:
            parts["vagues"] = (TABLE_IMPORTEE if self.table else TABLE_VAGUES)(R_table=self.resistance_vagues(V, charge), part=part)["R"]
        elif choix["vagues"]:
            parts["vagues"] = part * VAGUES_MICHELL(V=V, Lwl=self.L, Bwl=self.largeur(f), Tc=f["T"], g=G, rho=RHO_EAU)["R"]
        if choix["culot"]:
            Cf = (Rf or ITTC_1957(V=V, L=self.L, Sm=S, nu=NU_EAU, rho=RHO_EAU))["Cf"]
            parts["culot"] = part * CULOT(V=V, Lwl=self.L, Sm=S, Cf=Cf, A_maitre=f["A_maitre"], A_tableau=f["A_tableau"], g=G, rho=RHO_EAU)["R"]
        k_assiette, assiette = self.k_assiette or dict(k_vagues=0.0, k_tableau=0.0), dict(assiette=e.assiette / DEG, R_vagues=parts.get("vagues", 0.0), R_culot=parts.get("culot", 0.0))
        if choix["effet de l'assiette"]:
            parts["effet de l'assiette"] = EFFET_ASSIETTE(**assiette, **k_assiette)["R"]
        if choix["vagues de mer"]:
            parts["vagues de mer"] = part * VAGUES_DE_MER(V=V, TWS=e.TWS, TWA=e.TWA / DEG, Lwl=self.L, Bwl=self.largeur(f), Tc=f["T"], GYR=self.GYR, g=G, rho=RHO_EAU)["R"]
        xc, yc, zc = repere.point((f["x_carene"], 0.0, self.z_portance))
        droite, courbe = sum(parts.values()), self.vagues and self.vagues[self.charges[-1]]
        torseurs, portance, induite, alertes = [Torseur(-droite, x=xc, y=yc, z=zc)], 0.0, 0.0, []
        if choix["dérapage"]:
            r = CORPS_ELANCE(V=V, derapage=repere.angles()[2] / DEG, T=f["T"], rho=RHO_EAU)
            portance, induite = part * r["L"], part * r["D"]
            xe, ye, ze = repere.point((self.x_etrave, 0.0, self.z_portance))
            torseurs.append(Torseur(-induite, -portance, x=xe, y=ye, z=ze))
        if "vagues" in parts and choix["vagues"] is TABLE_VAGUES and part > 0 and not courbe.contient(V / NOEUD):
            alertes.append(f"{self.nom} : {V / NOEUD:.1f} nds, hors de la courbe de résistance de vagues ({courbe.x[0]:.0f} à {courbe.x[-1]:.0f} nds).")
        if len(self.charges) > 1 and charge > self.charges[-1] * 1.001:
            alertes.append(f"{self.nom} : charge de {charge / 1e3:.1f} t, au-delà du tableau ({self.charges[-1] / 1e3:.1f} t).")
        couples = {}
        if choix["assiette"]:
            My = ASSIETTE(**self.rappel(e.assiette, charge, poids))["My"]
            torseurs.append(couple_dans_route(e.derive, My=My))
            couples["assiette"] = My, "N·m"
            if self.moment:
                My = part * self.moment(V / NOEUD) * charge
                torseurs.append(couple_dans_route(e.derive, My=My))
                couples["vague du bateau, table importée"] = My, "N·m"
        connus = dict(V=V, L=self.L, Lwl=self.L, Bwl=self.largeur(f), Tc=f["T"], T=f["T"], Sm=S, k=self.k, Rf=Rf["R"] if Rf else 0.0, Cf=Rf["Cf"] if Rf else 0.002, A_maitre=f["A_maitre"],
                      A_tableau=f["A_tableau"], derapage=repere.angles()[2] / DEG, R_table=self.resistance_vagues(V, charge) if self.vagues else None, part=part,
                      ks=self.ks, TWS=e.TWS, TWA=e.TWA / DEG, GYR=self.GYR, **assiette, **k_assiette)
        yield self.nom, torseurs, dict(charge=charge, portance=portance, trainee=droite + induite, resistances=parts, alertes=alertes, connus=connus, parts={
            **{t: (v, "N") for t, v in parts.items()}, "dérapage": (portance, "N vers le vent"), "traînée du dérapage": (induite, "N"), **couples})


class CoqueMonocoque:
    """Coque de monocoque. Sa portance est comptée avec la quille : voir « effet de la coque » dans appendices.py."""
    famille = "eau"
    composantes = {
        "frottement": Composante(METHODES, "R", "V"),
        "rugosité": Composante((RUGOSITE,), "R", "ks"),
        "forme": Composante((FACTEUR_DE_FORME,), "R", "k"),
        "vagues": Composante((VAGUES_DELFT, VAGUES_MICHELL), "R", "V"),
        "gîte": Composante((GITE_DELFT,), "R", "gite"),
        "culot": Composante((CULOT,), "R", "V"),
        "vagues de mer": Composante((VAGUES_DE_MER,), "R", "TWS"),
        "coque planante": Composante((COQUE_PLANANTE,), "R", "V"),
        "couple de lacet": Composante((LACET_KEUNING, LACET_SIMPLE), "N", "derive"),
        "assiette": Composante((ASSIETTE,), "My", "assiette"),
    }

    def __init__(self, nom, placement, forme, x_avant=0.0, S0=None, integrale=None, k=0.05, A_tableau=0.0, GYR=0.25, masse=0.0, beta=10.0, largeur_bouchain=None, I_L=None, gravite=(None, None), ks=0.0):
        """forme : volume, Lwl, Bwl, Tc, LCB, LCF, Cp, Cm, Aw ; x_avant : perpendiculaire avant, dans le repère de la coque (m) ; gravite : x et z du centre de gravité du bateau (m) ; ks : rugosité (µm).

        À défaut : I_L d'une flottaison en parabole ; centre de gravité au-dessus du centre de carène ; largeur du bouchain, celle de la flottaison."""
        self.nom, self.placement, self.f, self.x_avant, self.table = nom, placement, forme, x_avant, None
        self.S0 = S0 or SURFACE_DELFT._calcul(**{n: forme[n] for n in SURFACE_DELFT.entrees})["S0"]
        self.I0 = integrale or integrale_estimee(forme["Lwl"], forme["Tc"], forme["Cm"])
        self.k, self.A_tableau, self.GYR, self.ks = k, A_tableau, GYR, ks
        self.I_L = I_L or forme["Aw"] * forme["Lwl"] ** 2 / 20
        self.gravite, self.moment = (x_avant - forme["LCB"] if gravite[0] is None else gravite[0], gravite[1] or 0.0), None
        self.planante = dict(masse=masse, lcg=self.gravite[0], beta=beta, B=largeur_bouchain or forme["Bwl"])
        self.choix = {t: c.methodes[0] for t, c in self.composantes.items()}
        self.choix.update({"forme": None, "culot": None, "vagues de mer": None, "coque planante": None, **({} if ks else {"rugosité": None})})       # la série de Delft contient déjà la forme

    def remarques(self):
        """{composante : ce qu'il faut savoir avant de la compter ou non}, affiché à côté du menu."""
        delft, forme = self.choix["vagues"] is VAGUES_DELFT, self.choix["forme"] is not None
        r = {"culot": "" if self.A_tableau else "tableau hors de l'eau à l'arrêt sur cette fiche (aire_tableau_m2 = 0) : la formule donne 0",
             "rugosité": "" if self.ks else "remplis d'abord la case « rugosité »",
             "vagues de mer": "" if self.choix["vagues de mer"] else "sans elle, le VPP suppose une eau plate",
             "coque planante": "" if self.choix["coque planante"] else "remplacerait toutes les lignes du dessus ; pour une coque à bouchains déjaugée"}
        r["forme"] = "comptée deux fois : la série de Delft la contient déjà" if delft and forme else "déjà contenue dans les vagues de la série de Delft" if delft else "" if forme else "Michell ne la contient pas : à compter à part"
        return r

    def importer(self, entete, colonnes):
        """vitesse_nds, puis R_vagues_N, qui remplace la résistance de vagues, coque droite, ou My_Nm, le moment d'assiette de la vague du bateau, ou les deux."""
        self.moment = moment_importe(colonnes, self.planante["masse"])
        if "R_vagues_N" in colonnes or not self.moment:
            self.table = Courbe(colonne(colonnes, "vitesse_nds"), colonne(colonnes, "R_vagues_N"), "Vagues, table importée")

    def soulager(self, charge, calculer=COQUE_SOULAGEE):
        """(dimensions, facteurs) de la carène pour ce que porte la coque (kg)."""
        f, part = self.f, min(max(charge / self.planante["masse"], 0.02), 2.0) if self.planante["masse"] else 1.0
        r = calculer(part=part, **{n: f[n] for n in ("volume", "Bwl", "Tc", "Aw")})
        return {**f, "volume": part * f["volume"], "Bwl": r["k_B"] * f["Bwl"], "Tc": r["k_T"] * f["Tc"], "Aw": r["k_B"] * f["Aw"]}, r

    def rappel(self, assiette, charge, poids=0.0):
        """Entrées de la formule ASSIETTE pour cette assiette (rad), ce que porte la coque et sa part du poids (kg)."""
        return dict(poids=poids, charge=max(charge, 0.02 * self.planante["masse"]), I_L=self.I_L * self.soulager(charge, COQUE_SOULAGEE._calcul)[1]["k_B"], assiette=assiette / DEG, x_G=self.gravite[0], x_B=self.x_avant - self.f["LCB"], z_G=self.gravite[1], z_B=-0.45 * self.f["Tc"], g=G, rho=RHO_EAU)

    def centre_de_carene(self, bateau, charge=None, assiette=0.0):
        recul = ASSIETTE._calcul(**self.rappel(assiette, charge))["recul"] if assiette else 0.0
        return bateau.placer(*self.placement).point((self.x_avant - self.f["LCB"] - recul, 0.0, -0.45 * self.f["Tc"]))

    def resistances(self, e, charge):
        """({composante : N} selon les méthodes choisies, valeurs connues). La coque planante remplace toutes les autres, sauf les vagues de mer."""
        (f, k), V, choix, parts, eau, Rf = self.soulager(charge), e.vitesse, self.choix, {}, dict(g=G, rho=RHO_EAU), None
        S = S0 = self.S0 * k["k_S"]
        A_tableau, planante = self.A_tableau * k["k_B"] * k["k_T"], {**self.planante, "masse": charge}
        prendre = lambda m: {n: f[n] for n in m.entrees if n in f}
        if choix["coque planante"]:
            r = COQUE_PLANANTE(V=V, **planante, nu=NU_EAU, **eau)
            parts.update({"coque planante": r["R"]})
        else:
            if choix["gîte"]:
                gitee = GITE_DELFT(V=V, gite=e.gite / DEG, S0=S0, **prendre(GITE_DELFT), **eau)
                S = gitee["Sm"]
            if choix["frottement"]:
                Rf = choix["frottement"](V=V, L=0.7 * f["Lwl"], Sm=S, nu=NU_EAU, rho=RHO_EAU)
                parts["frottement"] = Rf["R"]
            if choix["rugosité"] and Rf:
                parts["rugosité"] = RUGOSITE(ks=self.ks, V=V, L=0.7 * f["Lwl"], Rf=Rf["R"], nu=NU_EAU)["R"]
            if choix["forme"] and Rf:
                parts["forme"] = FACTEUR_DE_FORME(k=self.k, Rf=Rf["R"])["R"]
            if self.table:
                parts["vagues"] = TABLE_IMPORTEE(R_table=self.table(V / NOEUD), part=1.0)["R"]
            elif m := choix["vagues"]:
                parts["vagues"] = m(V=V, **prendre(m), **eau)["R"]
            if choix["gîte"]:
                parts["gîte"] = gitee["R"]
            if choix["culot"]:
                Cf = (Rf or ITTC_1957(V=V, L=0.7 * f["Lwl"], Sm=S, nu=NU_EAU, rho=RHO_EAU))["Cf"]
                parts["culot"] = CULOT(V=V, Lwl=f["Lwl"], Sm=S, Cf=Cf, A_maitre=f["Cm"] * f["Bwl"] * f["Tc"], A_tableau=A_tableau, **eau)["R"]
        if choix["vagues de mer"]:
            parts["vagues de mer"] = VAGUES_DE_MER(V=V, TWS=e.TWS, TWA=e.TWA / DEG, **prendre(VAGUES_DE_MER), GYR=self.GYR, **eau)["R"]
        return parts, dict(f, **planante, V=V, L=0.7 * f["Lwl"], S0=S0, Sm=S, k=self.k, Rf=Rf["R"] if Rf else 0.0, Cf=Rf["Cf"] if Rf else 0.002, A_maitre=f["Cm"] * f["Bwl"] * f["Tc"], A_tableau=A_tableau,
                           gite=e.gite / DEG, derive=e.derive / DEG, TWS=e.TWS, TWA=e.TWA / DEG, GYR=self.GYR, ks=self.ks, I0=self.I0 * k["k_T"] ** 2, rho=RHO_EAU)

    def efforts(self, e, bateau, charge, poids):
        if e.vol:
            yield self.nom, [], EN_L_AIR
            return
        (parts, connus), N, couples = self.resistances(e, charge), 0.0, []
        if m := self.choix["couple de lacet"]:
            N = m(**{n: connus[n] for n in m.entrees})["N"]
        x, y, z = self.centre_de_carene(bateau)
        R, moments = sum(parts.values()), {"couple de lacet": (N, "N·m")}
        if self.choix["assiette"]:
            My = ASSIETTE(**self.rappel(e.assiette, charge, poids))["My"]
            couples, moments["assiette"] = [couple_dans_route(e.derive, My=My)], (My, "N·m")
            if self.moment:
                My = self.moment(e.vitesse / NOEUD) * charge
                couples.append(couple_dans_route(e.derive, My=My))
                moments["vague du bateau, table importée"] = My, "N·m"
        alertes = [f"Coque : {e.vitesse / NOEUD:.1f} nds, hors de la table importée."] if self.table and not self.table.contient(e.vitesse / NOEUD) else []
        yield self.nom, [Torseur(-R, Mz=-N, x=x, y=y, z=z), *couples], dict(charge=charge, trainee=R, lacet=N, resistances=parts, alertes=alertes, connus=connus, parts={**{t: (v, "N") for t, v in parts.items()}, **moments})


class TraineeInduite:
    """Traînée induite de tout le bateau (coque, quilles et safrans) : tirant d'eau effectif de Keuning. À évaluer après les appendices.

    Elle rassemble les appendices dont la composante « traînée induite » est TIRANT_EFFECTIF. La formule vaut barre dans l'axe. Quand la barre change
    la portance du safran, on suit Day 2017, p. 22 : cet écart est retiré de la force antidérive, et l'écart de traînée induite du safran, calculé par
    la ligne portante, est ajouté. Sans quille dans la liste, il ne reste que la ligne portante des safrans.
    """
    nom, famille = "traînée induite", "eau"

    def __init__(self, coque, appendices):
        self.coque, self.appendices = coque, appendices

    def efforts(self, e, bateau):
        comptes = [a for a in self.appendices if not a.table and a.choix.get("traînée induite") is TIRANT_EFFECTIF]
        if not comptes:
            return
        quilles, safrans = [a for a in comptes if a.role != "safran"], [a for a in comptes if a.role == "safran"]
        q = max(quilles or safrans, key=lambda a: a.d["b"])
        details = {}
        if quilles:
            force, R = sum(a.dernier["L"] for a in quilles), 0.0
            for s in safrans:
                axe = s.portance(e, bateau, barre=0.0) if e.barre else s.dernier          # barre dans l'axe
                force += axe["L"]
                if e.barre:
                    R += s.induite(s.dernier) - s.induite(axe)
            f = self.coque.f
            tirant = max(-a.placement[0][2] + a.d["b"] * cos(a.placement[1]) for a in quilles)
            r = TIRANT_EFFECTIF(V=e.vitesse, gite=e.gite / DEG, T=tirant, Tc=f["Tc"], Bwl=f["Bwl"], Lwl=f["Lwl"], effilement=q.d["c_bas"] / q.d["c_haut"], F=force, g=G, rho=RHO_EAU)
            R, details = R + r["Ri"], dict(tirant_effectif=r["T_e"])
        else:
            R = sum(s.induite(s.dernier) for s in safrans)
        x, y, z = q.dernier["repere"].point((-q.dernier["x_cp"], 0.0, -q.dernier["s_cp"]))
        yield "traînée induite", [Torseur(-R, x=x, y=y, z=z)], dict(details, trainee=R, alertes=[], parts={"traînée induite": (R, "N")})


class Stabilite:
    """Redressement d'un monocoque : poids x bras de redressement, lu sur la courbe de la fiche ou calculé par la méthode de Delft."""
    nom, famille = "stabilité", "poids"

    def __init__(self, masse, courbe=None, coque=None, KG=None, ecart=0.0):
        """courbe : Courbe gîte (degrés) -> GZ (m) ; ecart (m) : centre de gravité, moins celui de la courbe ; coque et KG (m) : pour la méthode de Delft."""
        self.masse, self.courbe, self.coque, self.KG, self.ecart = masse, courbe, coque, KG, ecart
        possibles = tuple(m for m, ok in ((COURBE_GZ, courbe), (STABILITE_DELFT, KG is not None)) if ok)
        self.composantes = {"redressement": Composante(possibles, "GZ", "gite", facultative=False)}
        self.choix = {"redressement": possibles[0]}

    def bras(self, gite):
        """Bras de redressement (m) pour une gîte en degrés."""
        g = abs(gite)
        if self.choix["redressement"] is COURBE_GZ:
            GZ = COURBE_GZ(GZ_fiche=self.courbe(g), gite=g, ecart=self.ecart)["GZ"]
        else:
            f = self.coque.f
            GZ = STABILITE_DELFT(gite=g, KG=self.KG, Cwp=f["Aw"] / (f["Lwl"] * f["Bwl"]), **{n: f[n] for n in ("volume", "Lwl", "Bwl", "Tc")})["GZ"]
        return GZ if gite >= 0 else -GZ

    def efforts(self, e, bateau):
        g = e.gite / DEG
        GZ = 0.0 if e.vol else self.bras(g)                         # en vol, plus de poussée : le poids et les foils font tout le moment
        Mx = REDRESSEMENT(masse=self.masse, bras=GZ, g=G)["Mx"]
        alertes = [f"Stabilité : gîte de {g:.0f}°, hors de la courbe donnée."] if self.choix["redressement"] is COURBE_GZ and not self.courbe.contient(abs(g)) else []
        f = self.coque.f if self.coque else {}
        connus = dict(f, gite=abs(g), ecart=self.ecart, **({"GZ_fiche": self.courbe(abs(g))} if self.courbe else {}), **({"KG": self.KG} if self.KG is not None else {}), **({"Cwp": f["Aw"] / (f["Lwl"] * f["Bwl"])} if f else {}))
        yield "stabilité", [Torseur(Mx=Mx)], dict(GZ=GZ, alertes=alertes, connus=connus, parts={"redressement": (Mx, "N·m")})


class Equipage:
    """Équipage : son poids est déjà compté avec le bateau, dans l'axe ; ici, il passe à sa vraie place.

    place : (x, y, z) dans le repère du bateau au rappel maximal, y < 0 au vent. Le VPP choisit e.rappel, de 1 (rappel maximal) à -1 (sous le vent).
    """
    famille = "poids"

    def __init__(self, nom, masse, place):
        self.nom, self.masse, self.place = nom, masse, place

    def efforts(self, e, bateau):
        P = self.masse * G
        x, y, z = bateau.point((self.place[0], e.rappel * self.place[1], self.place[2]))
        xg, yg, zg = bateau.point((self.place[0], 0.0, self.place[2]))
        yield self.nom, [Torseur(Fz=-P, x=x, y=y, z=z), Torseur(Fz=P, x=xg, y=yg, z=zg)], dict(redressement=P * (yg - y), alertes=[], parts={"redressement": (P * (yg - y), "N·m")})

# -*- coding: utf-8 -*-
"""Vent réel (TWS, TWA) et vent apparent (AWS, AWA)."""
from .methode import Methode
from .reperes import DEG
from .sources import ORC

GRADIENT_ORC = Methode(
    "Gradient de vent de l'ORC", "théorie", f"{ORC}, éq. 7.1, p. 79",
    "loi logarithmique de la couche limite de l'atmosphère ; l'ORC y prend une rugosité de 0,005 m depuis 2022, d'après des mesures publiées sur les lieux de régate", dict(
        TWS=("m/s", 6.17, "vent réel à 10 m"), z=("m", 7.5, "hauteur au-dessus de l'eau")), """
    TWS_z = TWS * log(max(z, 0.1)/0.005) / log(10/0.005)       # m/s ; vent réel à la hauteur z ; 0,005 m : rugosité
""", "mer dégagée, vent établi, air ni bien plus chaud ni bien plus froid que l'eau", [("z", 0.1, 100, "hauteur (m)")])

VENT_APPARENT = Methode(
    "Vent apparent", "théorie", f"composition des vitesses (S1) ; {ORC}, éq. 7.2 et 7.3, p. 79, qui néglige la dérive",
    "géométrie : le bateau avance, donc il ajoute à la mesure du vent sa propre vitesse", dict(
        TWS_z=("m/s", 5.9, "vent réel à la hauteur de l'élément"), TWA=("degrés", 45.0, "angle entre la route et l'endroit d'où vient le vent réel"),
        vitesse=("m/s", 3.6, "vitesse du bateau"), derive=("degrés", 3.0, "angle entre l'axe du bateau et sa route"), gite=("degrés", 15.0, "gîte ; 0 pour le fardage")), """
    V_route   = TWS_z*cos(radians(TWA)) + vitesse                                                 # m/s    ; le long de la route
    V_travers = TWS_z*sin(radians(TWA))                                                           # m/s    ; en travers de la route
    V_axe     = V_route*cos(radians(derive)) + V_travers*sin(radians(derive))                     # m/s    ; dans l'axe du bateau
    V_mat     = (V_travers*cos(radians(derive)) - V_route*sin(radians(derive)))*cos(radians(gite))   # m/s ; en travers du mât
    AWS       = sqrt(V_axe**2 + V_mat**2)                                                         # m/s    ; AWS, vitesse du vent apparent
    AWA       = degrees(atan2(V_mat, V_axe))                                                      # degrés ; AWA, angle du vent apparent ; depuis l'axe du bateau
""", "bateau sans assiette ; le vent qui glisse le long du mât est sans effet")


def vent_apparent(e, z, gite=0.0, depuis_route=False, pour=""):
    """Résultat de VENT_APPARENT à la hauteur z (m) pour l'état e. depuis_route = True : AWA mesuré depuis la route, comme dans S2."""
    TWS_z = GRADIENT_ORC(pour, TWS=e.TWS, z=z)["TWS_z"] if e.gradient else e.TWS
    return dict(VENT_APPARENT(pour, TWS_z=TWS_z, TWA=e.TWA / DEG, vitesse=e.vitesse, derive=0.0 if depuis_route else e.derive / DEG, gite=gite / DEG), TWS_z=TWS_z)

# -*- coding: utf-8 -*-
"""Frottement et forme : les mêmes formules servent aux coques et aux appendices, avec leur longueur et leur surface mouillée."""
from .methode import Methode
from .reperes import NU_EAU, RHO_EAU
from .sources import FALTINSEN, HOERNER, HUGHES, ITTC, ORC, WHITE

RHO, NU = ("kg/m³", RHO_EAU, "masse volumique de l'eau"), ("m²/s", NU_EAU, "viscosité cinématique de l'eau")
_LISSE = "surface lisse, écoulement turbulent dès l'avant ; l'effet de la courbure est compté à part, dans la forme"


def _frottement(nom, nature, source, obtention, cf, hypotheses=_LISSE, domaine=(("Rn", 1e6, 1e10, "nombre de Reynolds"),), **tables):
    return Methode(nom, nature, source, obtention, dict(
        V=("m/s", 3.6, "vitesse de l'eau"), L=("m", 8.33, "longueur frottée : corde ; 70 % de la flottaison (monocoque) ; toute la flottaison (multicoque)"),
        Sm=("m²", 28.2, "surface mouillée"), nu=NU, rho=RHO), f"""
    Rn = max(V*L/nu, 1e4)              #   ; nombre de Reynolds
    {cf}
    R  = 0.5*rho*V**2 * Sm * Cf        # N ; résistance de frottement
""", hypotheses, list(domaine), **tables)


ITTC_1957 = _frottement(
    "ITTC 1957", "bassin de carène", f"{ITTC} ; {FALTINSEN}, éq. 2.4, p. 15", "ligne choisie en 1957 par la conférence des bassins de carène pour passer des maquettes aux navires, d'après des essais de plaques et de maquettes",
    "Cf = 0.075 / (log10(Rn) - 2)**2        #   ; coefficient de frottement")
HUGHES_1954 = _frottement(
    "Hughes 1954 (choix de l'ORC)", "bassin de carène", f"{HUGHES} ; {FALTINSEN}, éq. 2.67, p. 23 ; {ORC}, p. 58", "essais de traction de plaques planes, extrapolés à une plaque infiniment large ; plus bas que l'ITTC, il se complète d'un facteur de forme",
    "Cf = 0.066 / (log10(Rn) - 2.03)**2     #   ; coefficient de frottement")
LOI_DU_MUR = _frottement(
    "Faltinsen, éq. 2.61 (loi du mur)", "théorie", f"{FALTINSEN}, éq. 2.55, 2.57 et 2.61, p. 22-23, d'après {WHITE}",
    "bilan de quantité de mouvement sur une plaque plane, avec le profil de vitesse turbulent de l'éq. 2.50, dont les constantes sont mesurées ; l'éq. 2.61 est ici intégrée sur la longueur", """
    lam = solution(Rn, exp(0.4*(lam - 8))*(3.75*lam**2 - 43.528*lam + 170.765) - 26.9, 7, 80)   #  ; √(2/cf) au bout de la plaque ; l'éq. 2.57 donne Rn = ∫ λ² dRnθ, dont la primitive est à droite
    Rn_theta = lam * (3.75/lam - 24.778/lam**2) * exp(0.4*(lam - 8))                            #  ; Reynolds de l'épaisseur de quantité de mouvement au bout de la plaque, éq. 2.61
    Cf = 2*Rn_theta / Rn                                                                        #  ; coefficient de frottement moyen, éq. 2.55""",
    _LISSE + " ; 7 à 8 % sous la valeur que White juge exacte (Faltinsen, tableau 2.1)")
LOI_EN_PUISSANCE = _frottement(
    "Faltinsen, éq. 2.66 (loi en puissance)", "théorie", f"{FALTINSEN}, éq. 2.65 et 2.66, p. 23, d'après {WHITE}", "loi simple ajustée par White sur sa solution de la couche limite turbulente, puis intégrée sur la longueur",
    "Cf = 0.0303 * Rn**(-1/7)                #   ; coefficient de frottement", _LISSE + " ; à 3 % de la valeur que White juge exacte jusqu'à Rn = 10⁹", (("Rn", 1e6, 1e9, "nombre de Reynolds"),))
APPENDICE_ORC = _frottement(
    "Appendices, ORC", "règle de jauge", f"{ORC}, éq. 6.3 et 6.5, p. 59", "polynôme ajusté par l'ORC en 2022 sur ses anciennes tables, qui comptent une part d'écoulement laminaire aux petits nombres de Reynolds", """
    lR = log10(Rn)                                                                                #  ; logarithme du nombre de Reynolds
    Cf = 0.0000853*lR**4 - 0.0025252*lR**3 + 0.0278513*lR**2 - 0.1363492*lR + 0.2539752        #  ; coefficient de frottement, éq. 6.3""",
    "surface lisse et propre", (("Rn", 1e5, 3e8, "nombre de Reynolds"),))
METHODES = (ITTC_1957, HUGHES_1954, LOI_DU_MUR, LOI_EN_PUISSANCE)

_RF = ("N", 180.0, "résistance de frottement de la même surface")
FACTEUR_DE_FORME = Methode(
    "Facteur de forme k", "bassin de carène", f"{HUGHES} ; {FALTINSEN}, éq. 2.110, p. 41-42", "k se mesure en tirant la maquette assez lentement pour qu'elle ne fasse pas de vagues : ce qui dépasse le frottement de la plaque est la forme", dict(
        k=("", 0.05, "facteur de forme : 0,05 pour l'ORC ; 0,2 à 0,45 mesurés sur des coques rapides à tableau (Molland 1996)"), Rf=_RF), """
    R = k*Rf        # N ; résistance de forme ; pression visqueuse : la couche limite épaissit et l'eau décolle à l'arrière
""", "k ne dépend que de la forme, pas de la vitesse", [("k", 0, 0.65, "facteur de forme (0,65 : plus grande valeur mesurée par Molland)")])
_EPAISSEUR = ("", 0.15, "épaisseur / corde ; pour un bulbe, largeur / longueur")
FORME_ORC = Methode("Épaisseur du profil, ORC", "règle de jauge", f"{ORC}, éq. 6.4, p. 59", "fonction ajustée par l'ORC en 2022 sur ses anciennes tables, données pour des épaisseurs de 0, 10 et 20 %", dict(epaisseur=_EPAISSEUR, Rf=_RF), """
    k = 1.75*epaisseur + 30*epaisseur**4        #   ; facteur de forme, éq. 6.4
    R = k*Rf                                    # N ; traînée de forme
""", "profil à peu près symétrique, sans décollement", [("epaisseur", 0, 0.20, "épaisseur / corde")])
FORME_HOERNER = Methode("Épaisseur du profil, Hoerner", "soufflerie", f"{HOERNER}, chapitre 6 ; cours de R. Laval-Jeantet, voiliers, p. 4", "ajustement sur des mesures en soufflerie de profils sans portance", dict(epaisseur=_EPAISSEUR, Rf=_RF), """
    k = 2*epaisseur + 60*epaisseur**4           #   ; facteur de forme
    R = k*Rf                                    # N ; traînée de forme
""", "épaisseur maximale vers 30 % de la corde, sans décollement", [("epaisseur", 0, 0.25, "épaisseur / corde")])
FORME_BULBE = Methode("Bulbe, ORC", "règle de jauge", f"{ORC}, éq. 6.6, p. 59", "fonction ajustée par l'ORC, qui ne dit pas sur quelles données", dict(epaisseur=_EPAISSEUR, Rf=_RF), """
    t = min(epaisseur, 0.25)                                       #   ; plafond de l'ORC
    k = -13.1753*t**3 + 9.3842*t**2 - 0.7581*t + 0.1442            #   ; facteur de forme, éq. 6.6
    R = k*Rf                                                       # N ; traînée de forme
""", "bulbe allongé", [("epaisseur", 0, 0.25, "largeur / longueur")])
RUGOSITE = Methode(
    "Paroi rugueuse, White", "théorie réglée sur des essais", f"{FALTINSEN}, éq. 2.79, p. 29, d'après {WHITE}",
    "vitesse de l'eau mesurée près de parois couvertes de grains de sable serrés (Nikuradse) : la rugosité la ralentit comme le ferait une viscosité plus forte", dict(
        ks=("µm", 60.0, "hauteur des grains de sable équivalents : 1 pour un métal poli, 60 pour un antifouling (Faltinsen, p. 31)"), V=("m/s", 3.6, "vitesse de l'eau"), L=("m", 8.33, "longueur frottée"), Rf=_RF, nu=NU), """
    Rn   = max(V*L/nu, 1e4)                                          #   ; nombre de Reynolds
    Cf   = 0.075/(log10(Rn) - 2)**2                                  #   ; frottement d'une plaque lisse, ITTC 1957
    k    = 1e-6*ks * V/nu * sqrt(Cf/2)                               #   ; hauteur des grains, comparée à l'épaisseur de l'eau que la viscosité retient contre la paroi
    Cf_1 = 0.075/(log10(Rn/(1 + 0.3*k)) - 2)**2                      #   ; la plaque rugueuse freine comme une plaque lisse à un nombre de Reynolds plus petit
    Cf_r = 0.075/(log10(Rn/(1 + 0.3*k*sqrt(Cf_1/Cf))) - 2)**2        #   ; le même calcul, avec le frottement rugueux dans k
    R    = Rf*(Cf_r/Cf - 1)                                          # N ; frottement en plus
""", "grains serrés et réguliers, sans coquillages ; à 5 % près de la plaque rugueuse de Schlichting (Faltinsen, tableau 2.3)", [("ks", 0, 300, "rugosité (µm)"), ("Rn", 1e6, 1e10, "nombre de Reynolds")])
